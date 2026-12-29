"""NSS 1.2: vault format v4 (Argon2id recovery codes of 28 characters), and vaults of NSS 1.1 (v3). Run: python tests/test_v12.py"""
import base64, json, os, pathlib, sys, tempfile, time
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
import pyotp
import vault as vt
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

tmp = pathlib.Path(tempfile.mkdtemp()); P = tmp / "vault.json"
PW = "tomato lantern bicycle orbit"
b64 = lambda x: base64.b64encode(x).decode()


def write_v11(codes, secret):
    """A vault exactly as NSS 1.1 wrote it (format v3, 16-character codes hashed with SHA-256)."""
    dek, salt, iv, nonce = os.urandom(32), os.urandom(16), os.urandom(12), os.urandom(12)
    data = {"totp": secret, "last_step": 0, "entries": [{"site": "Mail", "user": "a", "pass": "b", "logo": None}]}
    P.write_text(json.dumps({"v": 3, "kdf": vt.KDF, "salt": b64(salt),
        "wrap": b64(iv + AESGCM(vt._derive(PW, salt, vt.KDF)).encrypt(iv, dek, b"nss-v3-wrap-pw")),
        "rec": [vt._wrap_code(dek, c) for c in codes], "nonce": b64(nonce),
        "data": b64(AESGCM(dek).encrypt(nonce, json.dumps(data).encode(), b"nss-vault-v3"))}))
    return dek


def refused(f):
    try:
        f()
    except vt.BadCredentials:
        return True
    return False

old = ["K7QM-2XRA-9PDT-W4HN", "AAAA-BBBB-CCCC-DDDD", "EEEE-FFFF-GGGG-HHHH"]
secret = vt.new_secret(); dek = write_v11(old, secret)

# opening (or a wrong Authenticator code) never converts: the new codes would be lost
v = vt.Vault.open(P, PW); assert v.v == 3 and v.new_codes is None and not v.check_totp("12345")
assert json.loads(P.read_text())["v"] == 3
assert v.check_totp(pyotp.TOTP(secret).now()) and json.loads(P.read_text())["v"] == 3
assert vt.Vault.open(P, PW).use_recovery(old[2]) == 2           # old codes still work before the conversion

# conversion: new vault key, new codes, nothing of the old format left, not even in the .bak copy
codes = v.upgrade(PW)
blob = json.loads(P.read_text())
assert blob["v"] == 4 and len(codes) == 8 and v.new_codes == codes and v.key != dek and v.entries[0]["site"] == "Mail"
assert json.loads(P.with_suffix(".bak").read_text())["v"] == 4
assert refused(lambda: vt.Vault.open_with_code(P, old[0])) and vt.Vault.open(P, PW).v == 4
print("1.1 vault converted: OK")

# recovery with a 1.1 vault that was never converted: old code + Authenticator, then new password and new codes
write_v11(old, secret)
r = vt.Vault.open_with_code(P, old[0]); assert r.check_second_code(old[1]) and not r.check_second_code(old[0])
assert r.finish_recovery("another long password 77") == 8 and len(r.new_codes) == 8 and r.v == 4
assert refused(lambda: vt.Vault.open(P, PW)) and refused(lambda: vt.Vault.open_with_code(P, old[2]))
assert vt.Vault.open_with_code(P, r.new_codes[7].lower().replace("-", " ")).entries[0]["user"] == "a"
print("1.1 vault recovered: OK")

# v4: every code opens it, a used code dies, trying a code costs a single Argon2 run however many codes there are
calls = []; real = vt._derive
vt._derive = lambda *a: calls.append(a) or real(*a)
w = vt.Vault.open_with_code(P, r.new_codes[3]); assert len(calls) == 1 and calls[0][2] == vt.RKDF
vt._derive = real
assert w.finish_recovery(PW) == 7 and refused(lambda: vt.Vault.open_with_code(P, r.new_codes[3]))
fresh = w.renew_recovery_codes(); assert refused(lambda: vt.Vault.open_with_code(P, r.new_codes[0]))
for c in fresh: assert vt.Vault.open_with_code(P, c).key == w.key
import math
assert vt.CODE_LENGTH * math.log2(len(vt.RECOVERY_ALPHABET)) >= 128
for c in ("", "-", fresh[0][:-1], old[0]): assert refused(lambda: vt.Vault.open_with_code(P, c)), c
t = time.time(); w.renew_recovery_codes(); print(f"8 new codes: {time.time() - t:.2f}s")
print("NSS 1.2 VAULT: ALL OK")
