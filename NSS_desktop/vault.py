"""Vault logic: encryption, storage, TOTP and recovery codes.

It does not depend on the GUI, so it can be used and tested on its own.

vault.json format, version 4 (NSS 1.2), the same as the phone app (vault.js). It is built only from primitives that known
quantum computer attacks do not break:
    {"v": 4, "kdf": {...}, "salt": "...", "wrap": "...", "rkdf": {...}, "rsalt": "...", "rec": ["...", ...],
     "nonce": "...", "data": "..."}
- "data" is the whole content (entries, TOTP secret) encrypted with AES-256-GCM by a random 32-byte vault key (DEK).
- "wrap" = nonce + AES-GCM(DEK) with a key from Argon2id(master password, salt).
- "rec" = one item per recovery code: nonce + AES-GCM(DEK) with a key from Argon2id(code, rsalt).
  A code has 28 random characters (about 138 bits): even a quantum search (Grover), which halves the bits, leaves about
  2^69 Argon2id runs. Each code can open the vault on its own and set a new password ("I forgot my password").
Version 3 (NSS 1.1) had codes of 16 characters (about 79 bits) and SHA-256("nss-v3-recovery" + salt + code) as their key.
Version 2 (NSS 1.0) took the data key straight from the password.
Both still open; upgrade(password), called after a complete login, turns them into version 4 with a new vault key and new
recovery codes.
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
from argon2.exceptions import HashingError
from argon2.low_level import Type, hash_secret_raw
from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

import sync

ISSUER = "NSS"                                  # name shown in the Authenticator app
MIN_PASSWORD = 10
TOTP_STEP = 30                                  # seconds a code stays valid
KDF = {"t": 3, "m": 65536, "p": 4}              # Argon2id: 3 passes, 64 MiB, 4 lanes
RKDF = {"t": 2, "m": 19456, "p": 1}             # Argon2id for the recovery codes: 2 passes, 19 MiB
CODE_LENGTH = 28
AAD = b"dnm-vault-v2"                           # version 2 data
AAD3, AAD_PW, AAD_RC = b"nss-vault-v3", b"nss-v3-wrap-pw", b"nss-v3-wrap-rc"
AAD4, AAD_PW4, AAD_RC4 = b"nss-vault-v4", b"nss-v4-wrap-pw", b"nss-v4-wrap-rc"
DATA_AAD = {2: AAD, 3: AAD3, 4: AAD4}
PW_AAD = {3: AAD_PW, 4: AAD_PW4}
MAX_CODES = 16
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
    """Recovery codes: 28 characters in seven groups, e.g. K7QM-2XRA-9PDT-W4HN-C6TB-Y3FE-M8JS."""
    def one():
        raw = "".join(secrets.choice(RECOVERY_ALPHABET) for _ in range(CODE_LENGTH))
        return "-".join(raw[i:i + 4] for i in range(0, CODE_LENGTH, 4))
    return [one() for _ in range(n)]


def norm_code(code: str) -> str:
    return re.sub(r"[-\s]", "", str(code).upper())


def _hash_code(code: str) -> str:                   # version 2 only
    return hashlib.sha256(norm_code(code).encode()).hexdigest()


# version 3 (NSS 1.1) recovery items
def _code_key(salt: bytes, code: str) -> bytes:
    return hashlib.sha256(b"nss-v3-recovery" + salt + norm_code(code).encode()).digest()


def _wrap_code(dek: bytes, code: str) -> str:
    salt, iv = os.urandom(16), os.urandom(12)
    return _b64(salt + iv + AESGCM(_code_key(salt, code)).encrypt(iv, dek, AAD_RC))


def _unwrap_code(rec: list, code: str):
    """(dek, index) if the code matches an item of "rec", else None."""
    for i, item in enumerate(rec):
        try:
            b = base64.b64decode(item, validate=True)
        except ValueError:
            continue
        if len(b) != 16 + 12 + 48:
            continue
        try:
            return AESGCM(_code_key(b[:16], code)).decrypt(b[16:28], b[28:], AAD_RC), i
        except InvalidTag:
            continue
    return None


# version 4 recovery items
def _slow_code_key(code: str, rsalt: bytes, rkdf: dict) -> bytes:
    return _derive(norm_code(code) or "-", rsalt, rkdf)


def _wrap_code4(dek: bytes, code: str, rsalt: bytes, rkdf: dict) -> str:
    iv = os.urandom(12)
    return _b64(iv + AESGCM(_slow_code_key(code, rsalt, rkdf)).encrypt(iv, dek, AAD_RC4))


def _unwrap_code4(rec: list, code: str, rsalt: bytes, rkdf: dict):
    key = AESGCM(_slow_code_key(code, rsalt, rkdf))
    for i, item in enumerate(rec):
        try:
            b = base64.b64decode(item, validate=True)
        except ValueError:
            continue
        if len(b) != 12 + 48:
            continue
        try:
            return key.decrypt(b[:12], b[12:], AAD_RC4), i
        except InvalidTag:
            continue
    return None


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
        string.ascii_lowercase, string.ascii_uppercase, string.digits, "!@#$%^&*")]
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
    except (ValueError, TypeError, RecursionError):
        raise VaultError("not_vault") from None
    if not isinstance(blob, dict) or blob.get("v") not in (2, 3, 4) or isinstance(blob.get("v"), bool):
        raise VaultError("incompatible")

    def sane(k):
        ints = isinstance(k, dict) and all(isinstance(k.get(x), int) and not isinstance(k.get(x), bool) for x in ("t", "m", "p"))
        return ints and 1 <= k["t"] <= 10 and 8 <= k["m"] <= 262144 and 1 <= k["p"] <= 16
    if not sane(blob.get("kdf")) \
            or not all(isinstance(blob.get(f), str) for f in ("salt", "nonce", "data")):
        raise VaultError("corrupted")
    if blob["v"] == 4 and (not sane(blob.get("rkdf")) or not isinstance(blob.get("rsalt"), str) or len(blob["rsalt"]) > 200):
        raise VaultError("corrupted")
    if blob["v"] >= 3:
        rec = blob.get("rec")
        if not isinstance(blob.get("wrap"), str) or len(blob["wrap"]) > 200 or not isinstance(rec, list) \
                or len(rec) > MAX_CODES or not all(isinstance(r, str) and len(r) <= 200 for r in rec):
            raise VaultError("corrupted")
    return blob


# --- Restoring a backup -------------------------------------------------------
# The backup is opened as a separate copy. Only when someone has really logged in to it does it take the place of the vault.
def _stage_dir() -> Path:
    return vault_path().with_name(vault_path().stem + ".restore")


def stage_backup(text: str) -> Path:
    """Puts the text of a backup in a copy of its own and returns its path; raises VaultError if it is not a vault."""
    check_blob(text)
    drop_stage()
    d = _stage_dir()
    d.mkdir(parents=True)
    try:
        os.chmod(d, 0o700)
    except OSError:
        pass
    (d / "vault.json").write_text(text, "utf-8")
    return d / "vault.json"


def drop_stage() -> None:
    shutil.rmtree(_stage_dir(), ignore_errors=True)


def copies_put_aside() -> list[Path]:
    """The vaults that were replaced by a restore (or by an import, until NSS 2.0)."""
    p = vault_path()
    return [f for f in p.parent.iterdir() if f.name.startswith(p.stem + ".before-") and f.suffix == ".bak"] if p.parent.is_dir() else []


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
        sync.clean(e)
        clean.append(e)
    sync.fill(clean, old=True)
    data["entries"], data["gone"] = clean, sync.clean_gone(data.get("gone"))
    data["head"] = data["head"] if sync._count(data.get("head")) else 0
    data["recovery"] = [c for c in data.get("recovery", []) if isinstance(c, str)] if isinstance(data.get("recovery"), list) else []
    # (versions 3 and 4 keep the codes outside "data"; Vault drops this list there)
    data["last_step"] = data.get("last_step") if isinstance(data.get("last_step"), int) else 0
    return data


def _derive(password: str, salt: bytes, kdf: dict) -> bytes:
    return hash_secret_raw(password.encode(), salt, kdf["t"], kdf["m"], kdf["p"], 32, Type.ID)


class Vault:
    """An open vault: keeps key and data in memory and saves them back encrypted."""

    def __init__(self, path: Path, key: bytes, salt: bytes, kdf: dict, data: dict, v: int = 4, wrap: str = "", rec=None,
                 rsalt: bytes = b"", rkdf: dict | None = None):
        self.path, self.key, self.salt, self.kdf, self.data = path, key, salt, kdf, data
        self.v, self.wrap, self.rec = v, wrap, list(rec or [])
        self.rsalt, self.rkdf = rsalt, dict(rkdf or RKDF)
        self.new_codes: list[str] | None = None     # set by upgrade(): show them once
        self.pending_codes: list[str] | None = None
        self._remember()

    def _remember(self) -> None:
        """Notes how the accounts are now: save() compares them with this to know what was changed and what was deleted."""
        self.data.setdefault("gone", {})
        self._seen = {e["id"]: sync.canon(e) for e in self.entries if "id" in e}

    def _stamp(self) -> None:
        """Before saving: dates the accounts that were changed and notes the deleted ones, for Google Drive."""
        for e in self.entries:
            sync.clean(e)
            if "id" in e and self._seen.get(e["id"], "") != sync.canon(e):
                e["mod"] = max(sync.now_ms(), e.get("mod", 0) + 1)
        sync.fill(self.entries, old=False)
        here = {e["id"] for e in self.entries}
        for i in self._seen:
            if i not in here:
                self.data["gone"][i] = sync.now_ms()
        self._remember()

    def _new_head(self) -> None:
        """The password, the Authenticator or the recovery codes changed: the newest ones win on every device."""
        self.data["head"] = max(sync.now_ms(), self.data.get("head", 0) + 1)

    @property
    def entries(self) -> list[dict]:
        return self.data["entries"]

    @property
    def recovery_left(self) -> int:
        return len(self.rec) if self.v >= 3 else len(self.data.get("recovery", []))

    @classmethod
    def create(cls, path: Path, password: str, secret: str, recovery_codes: list[str]) -> "Vault":
        dek = os.urandom(32)
        vault = cls(Path(path), dek, b"", dict(KDF), {"totp": secret, "last_step": 0, "entries": [], "gone": {}})
        vault._wrap_password(password)
        vault._set_codes(recovery_codes)
        vault.save()
        return vault

    @staticmethod
    def _read(path: Path) -> dict:
        try:
            return check_blob(Path(path).read_text("utf-8"))
        except VaultError:
            raise
        except (OSError, ValueError, UnicodeDecodeError):
            raise VaultError("unreadable") from None

    @classmethod
    def _decrypt(cls, path: Path, blob: dict, key: bytes) -> "Vault":
        try:
            nonce, ct, salt = (base64.b64decode(blob[k], validate=True) for k in ("nonce", "data", "salt"))
            data = json.loads(AESGCM(key).decrypt(nonce, ct, DATA_AAD[blob["v"]]))
            rsalt = base64.b64decode(blob["rsalt"], validate=True) if blob["v"] == 4 else b""
        except InvalidTag:
            raise BadCredentials("Invalid credentials.") from None
        except (ValueError, KeyError, TypeError, RecursionError):
            raise VaultError("unreadable") from None
        data = _clean_entries(data)
        if blob["v"] >= 3:
            data.pop("recovery", None)
            return cls(Path(path), key, salt, blob["kdf"], data, blob["v"], blob["wrap"], blob["rec"], rsalt, blob.get("rkdf"))
        return cls(Path(path), key, salt, blob["kdf"], data, 2)

    @classmethod
    def open(cls, path: Path, password: str) -> "Vault":
        """Opens with the master password. An older vault stays as it is: see upgrade()."""
        path = Path(path)
        return cls._open(path, cls._read(path), password)

    @classmethod
    def open_text(cls, text: str, password: str) -> "Vault":
        """The same for a vault that is not a file of this computer (the copy on Google Drive). Never save it: use adopt."""
        return cls._open(vault_path(), check_blob(text), password)

    @classmethod
    def _open(cls, path: Path, blob: dict, password: str) -> "Vault":
        try:
            pw_key = _derive(password, base64.b64decode(blob["salt"], validate=True), blob["kdf"])
        except (ValueError, HashingError):
            raise VaultError("corrupted") from None
        if blob["v"] == 2:
            return cls._decrypt(path, blob, pw_key)
        try:
            w = base64.b64decode(blob["wrap"], validate=True)
            dek = AESGCM(pw_key).decrypt(w[:12], w[12:], PW_AAD[blob["v"]])
        except (InvalidTag, ValueError):
            raise BadCredentials("Invalid credentials.") from None
        return cls._decrypt(path, blob, dek)

    @classmethod
    def open_with_code(cls, path: Path, code: str) -> "Vault":
        """"I forgot my password": opens the vault with a recovery code (not in version 2). Nothing changes yet: the app checks the
        Authenticator code (or a second recovery code), then calls finish_recovery(new_password)."""
        blob = cls._read(path)
        if blob["v"] < 3:
            raise VaultError("no_recovery")
        try:
            hit = _unwrap_code4(blob["rec"], code, base64.b64decode(blob["rsalt"], validate=True), blob["rkdf"]) \
                if blob["v"] == 4 else _unwrap_code(blob["rec"], code)
        except (ValueError, HashingError):
            raise VaultError("corrupted") from None
        if not hit:
            raise BadCredentials("Invalid credentials.")
        vault = cls._decrypt(path, blob, hit[0])
        vault.pending_codes = [norm_code(code)]
        return vault

    def check_second_code(self, code: str) -> bool:
        """True if this is a second, different recovery code ("I lost the password and the Authenticator")."""
        if self.pending_codes is None or norm_code(code) in self.pending_codes:
            return False
        hit = self._find_code(code)
        if not hit or not hmac.compare_digest(hit[0], self.key):
            return False
        self.pending_codes.append(norm_code(code))
        return True

    def finish_recovery(self, new_password: str) -> int:
        """Sets the new password and uses up the code(s) that opened the vault. Returns how many codes are left.
        A version 3 vault becomes version 4 here: its new codes are in new_codes, to show once."""
        if self.v < 4:
            self.pending_codes = None
            self.upgrade(new_password)
            return len(self.rec)
        for c in self.pending_codes or []:
            hit = self._find_code(c)
            if hit:
                self.rec.pop(hit[1])
        self.pending_codes = None
        self._wrap_password(new_password)
        self.save()
        return len(self.rec)

    def _wrap_password(self, password: str) -> None:
        self._new_head()
        self.salt, self.kdf, iv = os.urandom(16), dict(KDF), os.urandom(12)
        self.wrap = _b64(iv + AESGCM(_derive(password, self.salt, self.kdf)).encrypt(iv, self.key, PW_AAD[self.v]))

    def _set_codes(self, codes: list[str]) -> None:
        """Replaces all the recovery codes."""
        self._new_head()
        if self.v == 3:
            self.rec = [_wrap_code(self.key, c) for c in codes]
            return
        self.rsalt, self.rkdf = os.urandom(16), dict(RKDF)
        self.rec = [_wrap_code4(self.key, c, self.rsalt, self.rkdf) for c in codes]

    def _find_code(self, code: str):
        return _unwrap_code4(self.rec, code, self.rsalt, self.rkdf) if self.v == 4 else _unwrap_code(self.rec, code)

    def upgrade(self, password: str) -> list[str]:
        """Turns a vault of NSS 1.0 or 1.1 into version 4: new vault key, new password wrap, 8 new recovery codes (returned
        and kept in new_codes, to show once). Call it only after the whole login has succeeded, so the codes are always
        shown. The vault key changes too: a copy of the old file and an old code cannot open what is saved from now on.
        The password must be the current one (or, in finish_recovery, the new one)."""
        codes, data = new_recovery_codes(), dict(self.data)
        data.pop("recovery", None)
        nxt = Vault(self.path, os.urandom(32), b"", dict(KDF), data)
        nxt._wrap_password(password)
        nxt._set_codes(codes)
        nxt.save()                                  # if saving fails, this vault is still the old one
        nxt.save()                                  # again: the .bak copy must not keep the old format either
        nxt.new_codes = codes
        self.__dict__.update(nxt.__dict__)
        return codes

    def change_password(self, new_password: str) -> None:
        """Changes the master password; the recovery codes keep working."""
        if self.v < 3:
            raise VaultError("no_recovery")
        self._wrap_password(new_password)
        self.save()

    def renew_recovery_codes(self) -> list[str]:
        """8 new recovery codes; the old ones stop working. Returns them, to show once."""
        if self.v < 3:
            raise VaultError("no_recovery")
        codes = new_recovery_codes()
        self._set_codes(codes)
        self.save()
        return codes

    # -- Google Drive: the file there is a normal vault.json, without what belongs to this computer only
    LOCAL = ("drive", "browsers")

    def _head_digest(self) -> str:
        """Ties the outer part of the file (password and recovery codes) to the encrypted part: nobody can put an old one back."""
        return hashlib.sha256(json.dumps([self.kdf, _b64(self.salt), self.wrap, self.rkdf, _b64(self.rsalt), self.rec], sort_keys=True).encode()).hexdigest()

    def sync_text(self) -> str:
        data = {k: v for k, v in self.data.items() if k not in self.LOCAL}
        return self.to_text({**data, "head_digest": self._head_digest()})

    def sync_state(self) -> str:
        return sync.state(self.data)

    def merge_text(self, text: str) -> tuple[bool, bool]:
        """Puts the copy from Google Drive together with this vault. Returns (this vault changed, the copy on Drive is out of date).
        BadCredentials: that copy has another key (it belongs to another vault, see adopt)."""
        blob = check_blob(text)
        if blob["v"] != 4:
            raise BadCredentials("other vault")
        other = Vault._decrypt(self.path, blob, self.key)
        return self._merge(other)

    def _merge(self, other: "Vault") -> tuple[bool, bool]:
        before, theirs = self.sync_state(), other.sync_state()
        self.data.update(sync.merge(self.data, other.data))
        if other.data["head"] > self.data.get("head", 0) and other.data.get("head_digest") == other._head_digest():
            self.data.update(head=other.data["head"], totp=other.data["totp"], last_step=other.data["last_step"])
            for f in ("kdf", "salt", "wrap", "rkdf", "rsalt", "rec"):
                setattr(self, f, getattr(other, f))
        elif other.data["totp"] == self.data["totp"]:              # a code used on one device is used up on the other too
            self.data["last_step"] = max(self.data["last_step"], other.data["last_step"])
        self._remember()
        after = self.sync_state()
        return after != before, after != theirs

    def adopt(self, other: "Vault") -> None:
        """This device joins the vault on Google Drive (already opened with its password): the accounts are put together, and
        from now on the password, the Authenticator and the recovery codes are the ones of that vault."""
        self.data["head"] = -1
        self.key = other.key
        same = {(e["site"].lower(), e["user"], e.get("url", ""), e["pass"]): e["id"] for e in other.entries}
        here = {e["id"] for e in self.entries}
        for e in self.entries:                                     # the same account, written by hand on both: only one stays
            twin = same.pop((e["site"].lower(), e["user"], e.get("url", ""), e["pass"]), None)
            if twin and twin not in here:
                e["id"] = twin
        other.data["head_digest"] = other._head_digest()           # it was opened with its password: no doubt about it
        other.data["head"] = max(other.data["head"], 1)
        self._merge(other)

    def to_text(self, data: dict | None = None) -> str:
        nonce = os.urandom(12)
        data = self.data if data is None else data
        if "entries" in data:
            data = {**data, "entries": [sync.pack(e) for e in data["entries"]]}
        plain = json.dumps(data).encode()
        if self.v == 2:
            return json.dumps({"v": 2, "kdf": self.kdf, "salt": _b64(self.salt), "nonce": _b64(nonce),
                               "data": _b64(AESGCM(self.key).encrypt(nonce, plain, AAD))})
        codes = {"rkdf": self.rkdf, "rsalt": _b64(self.rsalt)} if self.v == 4 else {}
        return json.dumps({"v": self.v, "kdf": self.kdf, "salt": _b64(self.salt), "wrap": self.wrap, **codes, "rec": self.rec,
                           "nonce": _b64(nonce), "data": _b64(AESGCM(self.key).encrypt(nonce, plain, DATA_AAD[self.v]))})

    def save(self) -> None:
        self._stamp()
        text = self.to_text()
        self.path.parent.mkdir(parents=True, exist_ok=True)
        if self.path.parent.name in (".nss", "NSS", ".dnm_vault", "DNM Vault"):     # NSS's own folder: only you can open it
            try:
                os.chmod(self.path.parent, 0o700)
            except OSError:
                pass
        tmp = self.path.with_suffix(".tmp")
        tmp.write_text(text, "utf-8")
        try:
            os.chmod(tmp, 0o600)
        except OSError:
            pass
        if self.path.exists():
            shutil.copy2(self.path, self.path.with_suffix(".bak"))
        os.replace(tmp, self.path)                          # atomic write

    def put_in_place(self) -> None:
        """A backup opened from stage_backup() becomes the vault. The vault it replaces is kept, with date and time in its name."""
        target = vault_path()
        if target.exists():
            shutil.copy2(target, target.with_name(f"{target.stem}.before-restore-{time.strftime('%Y%m%d-%H%M%S')}.bak"))
        os.replace(self.path, target)
        self.path = target
        drop_stage()

    def check_totp(self, code: str) -> bool:
        """Accepts the code (with ±30 s tolerance) only once."""
        step = self.totp_step(code)
        if step:
            self.data["last_step"] = step                       # stops the same code being reused
            self.save()
        return bool(step)

    def totp_step(self, code: str) -> int:
        """The 30-second interval this code belongs to, 0 if it is wrong or was already used."""
        code = code.strip().replace(" ", "")
        if not (len(code) == 6 and code.isdigit()):
            return 0
        totp = pyotp.TOTP(self.data["totp"])
        now = int(time.time()) // TOTP_STEP
        for step in (now - 1, now, now + 1):
            if step > self.data["last_step"] and hmac.compare_digest(totp.at(step * TOTP_STEP), code):
                return step
        return 0

    def use_recovery(self, code: str) -> int | None:
        """Consumes a recovery code ("I lost my Authenticator"). Returns how many are left, or None if invalid."""
        if self.v >= 3:
            hit = self._find_code(code)
            if not hit or not hmac.compare_digest(hit[0], self.key):
                return None
            self.rec.pop(hit[1])
            self._new_head()
            self.save()
            return len(self.rec)
        stored_list = self.data["recovery"]
        h = _hash_code(code)
        for stored in stored_list:
            if hmac.compare_digest(stored, h):
                stored_list.remove(stored)
                self.save()
                return self.recovery_left
        return None

    def reset_mfa(self, secret: str, recovery_codes: list[str]) -> None:
        self.data.update(totp=secret, last_step=0)
        self._new_head()
        if self.v >= 3:
            self._set_codes(recovery_codes)
        else:
            self.data["recovery"] = [_hash_code(c) for c in recovery_codes]
        self.save()


def sync_state_of(text: str, key: bytes) -> str:
    """What the copy on Google Drive holds (see sync.state)."""
    return Vault._decrypt(vault_path(), check_blob(text), key).sync_state()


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
