"""Vault logic: encryption, storage, TOTP and recovery codes.

It does not depend on the GUI, so it can be used and tested on its own.

vault.json format (version 2):
    {"v": 2, "kdf": {...}, "salt": "...", "nonce": "...", "data": "..."}
"data" is the whole content (entries, TOTP secret, recovery codes) encrypted
with AES-256-GCM; the key is derived from the master password with Argon2id.
Nothing is stored in clear text on disk, not even the site names.
"""
import re
import base64
import hashlib
import hmac
import json
import os
import secrets
import shutil
import string
import time
from pathlib import Path

import pyotp
from argon2.low_level import Type, hash_secret_raw
from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

ISSUER = "NSS"                                  # name shown in the Authenticator app
MIN_PASSWORD = 10
TOTP_STEP = 30                                  # seconds a code stays valid
KDF = {"t": 3, "m": 65536, "p": 4}              # Argon2id: 3 passes, 64 MiB, 4 lanes
AAD = b"dnm-vault-v2"                         # kept unchanged on purpose: vaults made by older versions still open
RECOVERY_ALPHABET = "ABCDEFGHJKMNPQRSTUVWXYZ23456789"   # no I, L, O, 0, 1


class VaultError(Exception):
    """Vault cannot be read (missing, corrupted or from another version).
    The message is a language-neutral code: "incompatible" or "unreadable"."""


class BadCredentials(VaultError):
    """Wrong master password (or tampered file)."""


# --- File location ----------------------------------------------------------
def vault_path() -> Path:
    """Where vault.json lives.

    Windows: %APPDATA%\\NSS\\vault.json    others: ~/.nss/vault.json
    Override with the NSS_VAULT_FILE environment variable.

    Older versions were called "DNM Vault" and used another folder. If that old vault
    exists and no new one does, we keep using it, so nobody loses their passwords.
    """
    custom = os.environ.get("NSS_VAULT_FILE") or os.environ.get("DNM_VAULT_FILE")
    if custom:
        return Path(custom)
    if os.name == "nt":
        new = Path(os.environ.get("APPDATA", Path.home())) / "NSS" / "vault.json"
        old = Path(os.environ.get("APPDATA", Path.home())) / "DNM Vault" / "vault.json"
    else:
        new, old = Path.home() / ".nss" / "vault.json", Path.home() / ".dnm_vault" / "vault.json"
    return old if old.exists() and not new.exists() else new


# --- TOTP (Google/Microsoft Authenticator and compatible apps) ---------------
def new_secret() -> str:
    return pyotp.random_base32()


def provisioning_uri(secret: str) -> str:
    """otpauth:// address to turn into a QR code."""
    return pyotp.TOTP(secret).provisioning_uri(name="Vault", issuer_name=ISSUER)


def verify_code(secret: str, code: str) -> bool:
    """Plain check (used to confirm the initial setup)."""
    code = code.strip().replace(" ", "")
    return len(code) == 6 and code.isdigit() and pyotp.TOTP(secret).verify(code, valid_window=1)


def new_recovery_codes(n: int = 8) -> list[str]:
    def one():
        raw = "".join(secrets.choice(RECOVERY_ALPHABET) for _ in range(10))
        return f"{raw[:5]}-{raw[5:]}"
    return [one() for _ in range(n)]


def _hash_code(code: str) -> str:
    clean = code.upper().replace("-", "").replace(" ", "")
    return hashlib.sha256(clean.encode()).hexdigest()


# --- Random password ---------------------------------------------------------
# Common words and names that attackers try first (with numbers and symbols added). Same list in the phone app.
COMMON = frozenset("abc abcdef admin administrator agosto alessandro alessia alice amazon amore amoremio andrea angel angelo anna antonio apple april aprile asdf asdfgh august aurora autumn autunno azerty baby barbara baseball batman beatrice bianchi bologna bruno calcio carbonara carlo cassaforte chiara ciao ciaociao ciccio claudio colombo computer conti cristina cristo daniele davide december dicembre diego dio dragon edoardo elena elisa emanuele emma enrico esposito estate fabio facebook famiglia febbraio february federica federico ferrari filippo firenze football forza francesca francesco franco freedom gabriele gallo gennaio genova giacomo ginevra giorgio giovanna giovanni giugno giulia giuseppe god google greco hello honey ilaria ilove iloveyou instagram inter internet inverno italia jacopo january jesus july june juve juventus lamborghini lasagna lasagne laura lazio leonardo letmein lorenzo love lover luca luglio luigi maggio mamma march marco mare margherita maria marino mario martina marzo massimo master matteo mattia may michele microsoft milan milano monica monkey napoli netflix nicola nonna november novembre nss october ottobre palermo paola paolo papa papera pasquale passw0rd password passwort pasta pietro pizza pokemon primavera princess qwerty qwertyuiop qwertz riccardo ricci roberta roberto roma romano rosa rossi russo salvatore samsung sara secret segreto september sergio settembre shadow silvia simona simone soccer sofia sole spring starwars stefano stella summer sunshine superman teresa tesoro tiramisu tommaso topolino torino trustno valentina valeria vault venezia vincenzo welcome whatever winter zxcvbn".split(" "))
LEET = {"0": "o", "1": "i", "3": "e", "4": "a", "5": "s", "7": "t", "@": "a", "$": "s"}


def password_weakness(pw: str) -> str:
    """Why a new Master Password is too easy to guess, or "" if it is fine. Found in the security test:
    "Margherita2024!" (a common word + a year + a symbol) fell in 4 seconds to a small dictionary. Same rules as the phone app."""
    if len(pw) < MIN_PASSWORD:
        return "short"
    lower = pw.lower()
    if len(set(lower)) < 6:
        return "repeated"
    core = re.sub(r"^[^a-z]+|[^a-z]+$", "", lower)                    # numbers and symbols around the word go
    letters = re.sub(r"[^a-z]", "", "".join(LEET.get(c, c) for c in core))   # p@ssw0rd -> password
    extra = len(pw) - len(letters)
    two = any(i > 1 and letters[:i] in COMMON and letters[i:] in COMMON for i in range(len(letters)))
    if (len(letters) <= 3 or letters in COMMON or two) and extra <= 8:
        return "common"
    for seq in ("0123456789", "1234567890", "abcdefghijklmnopqrstuvwxyz", "qwertyuiop", "asdfghjkl", "zxcvbnm"):
        if any(seq[i:i + 6] in lower for i in range(len(seq) - 5)) and len(pw) < 16:
            return "sequence"
    return ""


def generate_password(length: int = 20) -> str:
    ambiguous = "Il1O0o"
    groups = ["".join(c for c in g if c not in ambiguous) for g in (
        string.ascii_lowercase, string.ascii_uppercase, string.digits, "!@#$%^&*()-_=+[]{}|;:,.<>?")]
    pool = "".join(groups)
    chars = [secrets.choice(g) for g in groups]            # at least one character per group
    chars += [secrets.choice(pool) for _ in range(max(length, 12) - len(chars))]
    secrets.SystemRandom().shuffle(chars)
    return "".join(chars)


# --- Vault -------------------------------------------------------------------
def check_blob(text: str) -> dict:
    """Checks the structure of a vault.json (no password needed) and returns it; raises VaultError otherwise.

    The Argon2 settings are bounded (as in the phone app): a crafted file cannot make NSS use gigabytes of memory
    or run for minutes when someone tries to log in.
    """
    try:
        blob = json.loads(text)
    except (ValueError, TypeError):
        raise VaultError("not_vault") from None
    if not isinstance(blob, dict) or blob.get("v") != 2:
        raise VaultError("incompatible")
    k = blob.get("kdf")
    ints = isinstance(k, dict) and all(isinstance(k.get(x), int) and not isinstance(k.get(x), bool) for x in ("t", "m", "p"))
    if not ints or not (1 <= k["t"] <= 10 and 8 <= k["m"] <= 262144 and 1 <= k["p"] <= 16) \
            or not all(isinstance(blob.get(f), str) for f in ("salt", "nonce", "data")):
        raise VaultError("corrupted")
    return blob


def _small_png(b64) -> bool:
    """A base64 PNG of at most 1024x1024 pixels (icons are stored as 100x100 PNGs). Anything else is dropped."""
    if not isinstance(b64, str) or len(b64) > 400_000:
        return False
    try:
        head = base64.b64decode(b64[:32], validate=True)
    except ValueError:
        return False
    if head[:8] != b"\x89PNG\r\n\x1a\n" or head[12:16] != b"IHDR":
        return False
    w, h = int.from_bytes(head[16:20], "big"), int.from_bytes(head[20:24], "big")
    return 1 <= w <= 1024 and 1 <= h <= 1024


def _clean_entries(data: dict) -> dict:
    """Keeps only well-formed accounts (text fields must be text), so a hand-edited or crafted vault cannot crash NSS."""
    if not isinstance(data, dict) or not isinstance(data.get("entries"), list) or not isinstance(data.get("totp"), str):
        raise VaultError("unreadable")
    clean = []
    for e in data["entries"]:
        if not isinstance(e, dict):
            continue
        e = dict(e)
        for f in ("site", "user", "pass"):
            e[f] = e.get(f) if isinstance(e.get(f), str) else ""
        if not _small_png(e.get("logo")):
            e["logo"] = None
        for f in ("url", "dish"):
            if f in e and not isinstance(e[f], str):
                e.pop(f)
        clean.append(e)
    data["entries"] = clean
    data["recovery"] = [c for c in data.get("recovery", []) if isinstance(c, str)] if isinstance(data.get("recovery"), list) else []
    data["last_step"] = data.get("last_step") if isinstance(data.get("last_step"), int) else 0
    return data


def _derive(password: str, salt: bytes, kdf: dict) -> bytes:
    return hash_secret_raw(password.encode(), salt, kdf["t"], kdf["m"], kdf["p"], 32, Type.ID)


class Vault:
    """An open vault: keeps key and data in memory and saves them back encrypted."""

    def __init__(self, path: Path, key: bytes, salt: bytes, kdf: dict, data: dict):
        self.path, self.key, self.salt, self.kdf, self.data = path, key, salt, kdf, data

    @property
    def entries(self) -> list[dict]:
        return self.data["entries"]

    @classmethod
    def create(cls, path: Path, password: str, secret: str, recovery_codes: list[str]) -> "Vault":
        salt = os.urandom(16)
        data = {"totp": secret, "last_step": 0,
                "recovery": [_hash_code(c) for c in recovery_codes], "entries": []}
        vault = cls(Path(path), _derive(password, salt, KDF), salt, dict(KDF), data)
        vault.save()
        return vault

    @classmethod
    def open(cls, path: Path, password: str) -> "Vault":
        path = Path(path)
        try:
            blob = check_blob(path.read_text("utf-8"))
            salt, nonce, ct = (base64.b64decode(blob[k], validate=True) for k in ("salt", "nonce", "data"))
            key = _derive(password, salt, blob["kdf"])
            data = json.loads(AESGCM(key).decrypt(nonce, ct, AAD))
        except InvalidTag:
            raise BadCredentials("Invalid credentials.") from None
        except VaultError:
            raise
        except (OSError, ValueError, KeyError, TypeError):
            raise VaultError("unreadable") from None
        return cls(path, key, salt, blob["kdf"], _clean_entries(data))

    def save(self) -> None:
        nonce = os.urandom(12)
        ct = AESGCM(self.key).encrypt(nonce, json.dumps(self.data).encode(), AAD)
        blob = {"v": 2, "kdf": self.kdf, "salt": _b64(self.salt), "nonce": _b64(nonce), "data": _b64(ct)}
        self.path.parent.mkdir(parents=True, exist_ok=True)
        if self.path.parent.name in (".nss", "NSS", ".dnm_vault", "DNM Vault"):     # NSS's own folder: only you can open it
            try:
                os.chmod(self.path.parent, 0o700)
            except OSError:
                pass
        tmp = self.path.with_suffix(".tmp")
        tmp.write_text(json.dumps(blob), "utf-8")
        try:
            os.chmod(tmp, 0o600)
        except OSError:
            pass
        if self.path.exists():
            shutil.copy2(self.path, self.path.with_suffix(".bak"))
        os.replace(tmp, self.path)                          # atomic write

    def check_totp(self, code: str) -> bool:
        """Accepts the code (with ±30 s tolerance) only once."""
        code = code.strip().replace(" ", "")
        if not (len(code) == 6 and code.isdigit()):
            return False
        totp = pyotp.TOTP(self.data["totp"])
        now = int(time.time()) // TOTP_STEP
        for step in (now - 1, now, now + 1):
            if step > self.data["last_step"] and hmac.compare_digest(totp.at(step * TOTP_STEP), code):
                self.data["last_step"] = step               # stops the same code being reused
                self.save()
                return True
        return False

    def use_recovery(self, code: str) -> int | None:
        """Consumes a recovery code. Returns how many are left, or None if invalid."""
        h = _hash_code(code)
        for stored in self.data["recovery"]:
            if hmac.compare_digest(stored, h):
                self.data["recovery"].remove(stored)
                self.save()
                return len(self.data["recovery"])
        return None

    def reset_mfa(self, secret: str, recovery_codes: list[str]) -> None:
        self.data.update(totp=secret, last_step=0, recovery=[_hash_code(c) for c in recovery_codes])
        self.save()


def _b64(b: bytes) -> str:
    return base64.b64encode(b).decode()


def normalize_host(text):
    """'https://www.Example.com:8443/login?x=1' -> 'example.com'. Returns '' if it is not a usable website address."""
    s = (text or "").strip().lower()
    if not s:
        return ""
    s = re.sub(r"^[a-z][a-z0-9+.-]*://", "", s)
    s = re.split(r"[/?#]", s, maxsplit=1)[0]
    s = re.sub(r"^.*@", "", s)
    s = re.sub(r":\d+$", "", s)
    s = re.sub(r"^www\.", "", s).rstrip(".")
    return s if re.fullmatch(r"[a-z0-9-]+(\.[a-z0-9-]+)+", s) else ""
