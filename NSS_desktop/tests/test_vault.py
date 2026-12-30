import json, os, sys, tempfile, time
from pathlib import Path
sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parent.parent))
import pyotp
import vault as vt

# Vettore ufficiale RFC 6238 (SHA1, t=59 -> 94287082, ultime 6 cifre 287082)
assert pyotp.TOTP("GEZDGNBVGY3TQOJQGEZDGNBVGY3TQOJQ").at(59) == "287082"

d = Path(tempfile.mkdtemp()); p = d / "sub" / "vault.json"
PWD = "una-master-password-lunga"
secret = vt.new_secret(); codes = vt.new_recovery_codes()
assert len(codes) == 8 and len(set(codes)) == 8 and all(len(c) == 34 and c[4::5] == "------" for c in codes)

v = vt.Vault.create(p, PWD, secret, codes)
v.entries.append({"site": "ExampleSITE", "user": "mario@example.com", "pass": "Segr3to!", "logo": None})
v.save()
raw = p.read_text()
for needle in ("ExampleSITE", "mario@example.com", "Segr3to!", secret, codes[0]):
    assert needle not in raw, needle                      # niente in chiaro sul disco
assert set(json.loads(raw)) == {"v", "kdf", "salt", "wrap", "rkdf", "rsalt", "rec", "nonce", "data"} and json.loads(raw)["v"] == 4 and len(json.loads(raw)["rec"]) == 8

# riapertura + password errata
v2 = vt.Vault.open(p, PWD)
assert v2.entries[0]["pass"] == "Segr3to!"
try: vt.Vault.open(p, "sbagliata-sbagliata"); raise SystemExit("password errata accettata!")
except vt.BadCredentials: pass

# file manomesso / non valido / versione diversa
blob = json.loads(raw); blob["data"] = blob["data"][:-4] + "AAAA"
bad = d / "bad.json"; bad.write_text(json.dumps(blob))
try: vt.Vault.open(bad, PWD); raise SystemExit("file manomesso accettato!")
except vt.VaultError: pass
bad.write_text("non è json")
try: vt.Vault.open(bad, PWD); raise SystemExit("json invalido accettato!")
except vt.VaultError as e: assert not isinstance(e, vt.BadCredentials)
bad.write_text(json.dumps({"v": 1}))
try: vt.Vault.open(bad, PWD); raise SystemExit("v1 accettato!")
except vt.VaultError: pass

# TOTP: codice giusto, riuso rifiutato, codice sbagliato, formato errato
totp = pyotp.TOTP(secret)
code = totp.now()
assert vt.verify_code(secret, code) and not vt.verify_code(secret, "000000" if code != "000000" else "111111")
assert v2.check_totp(code) is True
assert v2.check_totp(code) is False                       # replay
assert vt.Vault.open(p, PWD).check_totp(code) is False    # replay persiste dopo riapertura
nxt = totp.at(time.time() + 30)                           # codice del passo successivo: accettato (+1)
assert v2.check_totp(nxt) is True
old = totp.at(time.time() - 3 * 30)                       # troppo vecchio
assert v2.check_totp(old) is False
for junk in ("", "12345", "abcdef", "1234567", "      "):
    assert v2.check_totp(junk) is False

# recovery code: normalizzazione, monouso
left = v2.use_recovery(codes[0].lower().replace("-", " "))
assert left == 7 and v2.use_recovery(codes[0]) is None and v2.use_recovery("AAAAA-AAAAA") is None
assert vt.Vault.open(p, PWD).use_recovery(codes[1]) == 6

# reset MFA
s2, c2 = vt.new_secret(), vt.new_recovery_codes()
v2.reset_mfa(s2, c2)
v3 = vt.Vault.open(p, PWD)
assert v3.data["totp"] == s2 and v3.use_recovery(codes[2]) is None and v3.use_recovery(c2[0]) == 7
assert v3.check_totp(pyotp.TOTP(s2).now())

# backup .bak e nessun .tmp residuo
assert p.with_suffix(".bak").exists() and not p.with_suffix(".tmp").exists()
assert vt.Vault.open(p.with_suffix(".bak"), PWD)

# URI otpauth
uri = vt.provisioning_uri(secret)
assert uri.startswith("otpauth://totp/") and f"secret={secret}" in uri and "issuer=NSS" in uri, uri

# sito web delle voci (compilazione automatica sul telefono)
assert vt.normalize_host("https://www.Example.com:8443/a?b=1#c") == "example.com"
assert vt.normalize_host("user:pw@Example.COM/path") == "example.com"
assert vt.normalize_host("github.com") == "github.com"
assert vt.normalize_host("") == "" and vt.normalize_host("localhost") == "" and vt.normalize_host("not a host") == "" and vt.normalize_host(None) == ""

# generatore
import collections
for L in (5, 12, 20, 64):
    for _ in range(300):
        pw = vt.generate_password(L)
        assert len(pw) == max(L, 12)
        assert not set(pw) & set("Il1O0o")
        assert any(c.islower() for c in pw) and any(c.isupper() for c in pw)
        assert any(c.isdigit() for c in pw) and any(not c.isalnum() for c in pw)
assert len({vt.generate_password() for _ in range(1000)}) == 1000

# percorso
os.environ["NSS_VAULT_FILE"] = "/tmp/x/vault.json"; assert vt.vault_path().as_posix() == "/tmp/x/vault.json"
os.environ["DNM_VAULT_FILE"] = "/tmp/old/vault.json"; assert vt.vault_path().as_posix() == "/tmp/x/vault.json"   # NSS_ wins over the old name
del os.environ["NSS_VAULT_FILE"]; assert vt.vault_path().as_posix() == "/tmp/old/vault.json"                   # the old name still works
del os.environ["DNM_VAULT_FILE"]; print("path default:", vt.vault_path())
# an existing vault from the old "DNM Vault" folder keeps being used until a new one exists
import tempfile, pathlib
home = pathlib.Path(tempfile.mkdtemp()); old = home / ".dnm_vault"; old.mkdir(); (old / "vault.json").write_text("{}")
saved_home = os.environ.get("HOME"); os.environ["HOME"] = str(home)
if os.name != "nt": assert vt.vault_path() == old / "vault.json"
(home / ".nss").mkdir(); (home / ".nss" / "vault.json").write_text("{}")
if os.name != "nt": assert vt.vault_path() == home / ".nss" / "vault.json"
if saved_home: os.environ["HOME"] = saved_home

# tempo di derivazione
t = time.time(); vt.Vault.open(p, PWD); print(f"apertura vault: {time.time()-t:.2f}s")
print("TUTTI I TEST OK")
