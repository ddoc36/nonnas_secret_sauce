"""Security regression tests (from the penetration test, see PENTEST.md). Run: python tests/test_security.py

They attack the real code: tampered and hostile vault files, image bombs, weak master passwords, file permissions."""
import base64, json, os, pathlib, stat, struct, sys, tempfile, time, zlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
os.environ["HOME"] = os.environ["APPDATA"] = tempfile.mkdtemp()      # APPDATA too: on Windows the real vault lives there
os.environ.pop("NSS_VAULT_FILE", None); os.environ.pop("DNM_VAULT_FILE", None)
import vault as vt
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

PW = "tomato lantern bicycle orbit"
P = vt.vault_path()
v = vt.Vault.create(P, PW, vt.new_secret(), vt.new_recovery_codes())
v.entries.append({"site": "Bank", "user": "u", "pass": "Plaintext-Needle-7781", "logo": None}); v.save()
good = json.loads(P.read_text())


def opens(blob):
    P.write_text(blob if isinstance(blob, str) else json.dumps(blob))
    t0 = time.time()
    try:
        vt.Vault.open(P, PW); r = "opened"
    except vt.BadCredentials:
        r = "bad"
    except vt.VaultError as e:
        r = f"err:{e}"
    assert time.time() - t0 < 5, "a crafted file must not make NSS hang"
    return r


def flip(b64):
    b = bytearray(base64.b64decode(b64)); b[3] ^= 1; return base64.b64encode(bytes(b)).decode()

# 1. tampering is detected; absurd Argon2 settings are refused before any work (no memory / CPU exhaustion)
assert opens({**good, "data": flip(good["data"])}) == "bad"
assert opens({**good, "nonce": flip(good["nonce"])}) == "bad"
assert opens({**good, "kdf": {"t": 1, "m": 8192, "p": 1}}) == "bad"
for kdf in ({"t": 3, "m": 67108864, "p": 4}, {"t": 1000, "m": 65536, "p": 4}, {"t": True, "m": True, "p": True}, {"t": "3", "m": 1, "p": 1}):
    assert opens({**good, "kdf": kdf}) == "err:corrupted", kdf
for junk in ("[1,2]", "<html>", json.dumps(good)[:50]):
    assert opens(junk).startswith("err:"), junk
assert opens({**good, "wrap": flip(good["wrap"])}) == "bad"                 # 1.1: the wrapped vault key
assert opens({**good, "rec": "x"}) == "err:corrupted" and opens({**good, "rec": ["A" * 300]}) == "err:corrupted"
assert opens({**good, "rec": good["rec"] * 3}) == "err:corrupted"                # at most 16 recovery slots
assert opens({**good, "v": True}) == "err:incompatible"
for rkdf in ({"t": 2, "m": 67108864, "p": 1}, {"t": 1000, "m": 19456, "p": 1}, None):
    assert opens({**good, "rkdf": rkdf}) == "err:corrupted"                 # 1.2: Argon2 settings of the recovery codes
assert opens({**good, "v": 3}) == "bad"                                     # version 4 cannot be passed off as version 3
assert opens(good) == "opened"
print("tampering: OK")

# 2. hostile content encrypted with the right password is cleaned instead of crashing the app
key = vt.Vault.open(P, PW).key                            # 1.1: the random vault key (DEK)


def png(w, h):
    def chunk(t, d): return struct.pack(">I", len(d)) + t + d + struct.pack(">I", zlib.crc32(t + d) & 0xffffffff)
    z = zlib.compressobj(9); row = b"\0" * (1 + (w + 7) // 8)
    return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 1, 0, 0, 0, 0)) + \
        chunk(b"IDAT", b"".join(z.compress(row) for _ in range(h)) + z.flush()) + chunk(b"IEND", b"")
bomb = base64.b64encode(png(30000, 30000)).decode()
small = base64.b64encode(png(100, 100)).decode()
data = {"totp": "JBSWY3DPEHPK3PXP", "last_step": "x", "recovery": "no",
        "entries": [None, 5, [1], {"site": 7, "user": None, "pass": {"a": 1}, "logo": 12, "url": 3, "dish": ["x"]},
                    {"site": "Bomb", "user": "u", "pass": "p", "logo": bomb}, {"site": "Ok", "user": "u", "pass": "p", "logo": small}]}
nonce = os.urandom(12)
P.write_text(json.dumps({**good, "nonce": base64.b64encode(nonce).decode(),
                         "data": base64.b64encode(AESGCM(key).encrypt(nonce, json.dumps(data).encode(), vt.AAD4)).decode()}))
h = vt.Vault.open(P, PW)
assert [e["site"] for e in h.entries] == ["", "Bomb", "Ok"] and all(isinstance(e["pass"], str) for e in h.entries)
assert h.entries[1]["logo"] is None and h.entries[2]["logo"] == small and "url" not in h.entries[0]
print("hostile vault content: OK")

# 3. an image bomb passed straight to the drawing of an account is ignored quickly (the desktop draws icons with Pillow)
os.environ.setdefault("DISPLAY", ":0")
try:
    import main
    t0 = time.time(); assert main.look.icon_image(bomb) is None and time.time() - t0 < 2
    print("image bomb: OK")
except ImportError as e:                                  # no Tk in this environment
    print("image bomb: skipped (", e, ")")

# 4. easy master passwords are refused; random words and generated passwords are accepted
for weak in ("Margherita2024!", "Juventus1897!!", "P@ssw0rd123456", "CiaoAmore2024!", "MarioRossi2024!", "aaaaaaaaaaaaaaa", "123456789012"):
    assert vt.password_weakness(weak), weak
for strong in ("tomato lantern bicycle orbit", "Xk9#mQ2v!rTz7pLw", "v8Tq-2mWz-pL4r-K9xs"):
    assert not vt.password_weakness(strong), strong
assert not any(vt.password_weakness(vt.generate_password()) for _ in range(2000))
assert vt.MIN_PASSWORD == 10 and not vt.password_weakness("q7Hk2LmP9x") and vt.password_weakness("q7Hk2LmP9") == "short"   # minimum 10
print("master password strength: OK")

# 5. nothing readable on disk; only the owner can open the folder and the files
vt.Vault.create(P, PW, vt.new_secret(), vt.new_recovery_codes()).save()
for f in P.parent.iterdir():
    assert b"Plaintext-Needle" not in f.read_bytes() and b"Bank" not in f.read_bytes(), f
if os.name != "nt":
    assert stat.S_IMODE(os.stat(P.parent).st_mode) == 0o700 and stat.S_IMODE(os.stat(P).st_mode) == 0o600
print("data at rest: OK")
# a file nested thousands of times (an import, or the copy on Google Drive) is refused, not a crash
try:
    vt.Vault.open_text("[" * 200_000, "x"); raise SystemExit("nested file accepted")
except vt.VaultError:
    pass
print("SECURITY TESTS: ALL OK")
