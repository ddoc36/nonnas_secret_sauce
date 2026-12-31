"""The browser extension's side of NSS: matching, connecting, tokens, the private pipe. Run: python tests/test_browser.py"""
import json, os, pathlib, stat, struct, subprocess, sys, tempfile, threading, time
ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
home = pathlib.Path(tempfile.mkdtemp())
os.environ.update(HOME=str(home), NSS_BRIDGE_DIR=str(home / "b"), NSS_VAULT_FILE=str(home / "vault.json"))
import browser_link as bl, nss_host, vault as vt
from sitematch import site_matches as m
from multiprocessing import AuthenticationError
from multiprocessing.connection import Client

# 1. websites
for a, b in (("github.com", "github.com"), ("github.com", "gist.github.com"), ("https://www.example.co.uk/x", "login.example.co.uk"), ("alice.github.io", "alice.github.io")):
    assert m(a, b), (a, b)
for a, b in (("github.com", "github.com.evil.net"), ("github.com", "evilgithub.com"), ("bank.co.uk", "evil.co.uk"), ("alice.github.io", "bob.github.io"),
             ("github.io", "bob.github.io"), ("mail.example.com", "accounts.example.com"), ("", "github.com"), ("github.com", ""), ("com", "github.com")):
    assert not m(a, b), (a, b)
print("websites: OK")

# 2. requests
vault = vt.Vault.create(vt.vault_path(), "tomato lantern bicycle orbit", vt.new_secret(), vt.new_recovery_codes())
vault.entries.extend([{"site": "GitHub", "user": "mario", "pass": "S3gret!", "url": "github.com", "logo": None},
                  {"site": "Bank", "user": "mario", "pass": "bank-pass", "url": "bank.example.com", "logo": None},
                  {"site": "Old", "user": "x", "pass": "no-url", "logo": None}])
box, events = {"v": vault}, []
link = bl.BrowserLink(lambda: box["v"], lambda: box["v"].save(), lambda: events.append("show"), lambda *a: events.append(a))
link.key = os.urandom(32)
err = lambda **q: link.handle(q).get("error")
L = dict(op="list", host="github.com")
assert err(**L) == err(**L, token="") == err(**L, token="x") == err(**L, token=None) == err(**L, token=["x"]) == "not_connected"
assert err(op="pair", code="") == err(op="pair", code="123456") == "no_code"             # no code on screen: nobody can connect
code = link.new_code(); bad = "000000" if code != "000000" else "111111"
assert [err(op="pair", code=bad) for _ in range(5)] == ["wrong_code"] * 4 + ["no_code"] and err(op="pair", code=code) == "no_code"
code = link.new_code(); link.code_until = time.time() - 1; assert err(op="pair", code=code) == "no_code"
code = link.new_code(); r = link.handle(dict(op="pair", code=code, name="Chrome\n<b>" + "x" * 99)); tok = r["token"]
assert r["ok"] and err(op="pair", code=code) == "no_code" and len(link.browsers()[0]["name"]) == 30 and "\n" not in link.browsers()[0]["name"]
assert tok not in json.dumps(vault.data)                                                   # only its hash is kept
a = link.handle({**L, "token": tok})["accounts"]; assert [x["site"] for x in a] == ["GitHub"] and "pass" not in a[0] and "S3gret!" not in json.dumps(a)
G = dict(op="get", host="github.com", token=tok, ref=a[0]["ref"])
assert a[0]["exact"] and not link.handle({**L, "host": "gist.github.com", "token": tok})["accounts"][0]["exact"]          # only the very same website is filled by itself
assert link.handle(G) == {"ok": True, "user": "mario", "pass": "S3gret!"} and events[-1][0] == "filled"
assert err(**{**G, "host": "bank.example.com"}) == err(**{**G, "ref": "0" * 32}) == err(**{**G, "ref": None}) == "not_found"
assert err(**{**G, "host": "github.com.evil.net"}) == "not_found" and err(**{**G, "host": None}) == err(**{**G, "op": "all"}) == "bad_request"
# saving what was typed in the browser
S = dict(host="github.com", user="mario", token=tok)
for u in ("Mario", "mario2", "mario@x.it"): assert link.handle({**S, "op": "check", "user": u, "pass": "x"})["state"] == "new", u          # another account
assert link.handle({**S, "op": "check", "user": "mario ", "pass": "x"})["state"] == "changed"
assert [bl.clean_user(u) for u in (" Nina@Example.com ", "nina @example.com", " Mario Rossi ", "@Nick")] == ["nina@example.com"] * 2 + ["Mario Rossi", "@Nick"]
assert link.handle({**S, "op": "check", "pass": "S3gret!"})["state"] == "same" and link.handle({**S, "op": "check", "pass": "x"})["state"] == "changed"
assert link.handle({**S, "op": "check", "user": "", "pass": "S3gret!"})["state"] == "same"                                       # user name not seen, password known
n = len(vault.entries); assert link.handle({**S, "op": "save", "pass": "new-pw"})["ok"] and len(vault.entries) == n and vault.entries[0]["pass"] == "new-pw"
assert vault.entries[1]["pass"] == "bank-pass"
assert link.handle(dict(op="save", host="www.shop.example.org", user="eva", token=tok, **{"pass": "p1"}))["ok"] and vault.entries[-1]["url"] == "shop.example.org" and events[-1][0] == "saved"
for bad in ({"pass": ""}, {"pass": None}, {"pass": "x" * 1001}, {"pass": "x", "user": 5}, {"pass": "x", "host": "nope"}): assert err(**{**S, "op": "save", **bad}) == "bad_request", bad
assert err(**{**S, "op": "save", "pass": "x", "token": "zz"}) == "not_connected" and err(op="add", host="github.com", token="zz") == "not_connected"
real, link.save = link.save, lambda: (_ for _ in ()).throw(OSError("disk full"))
try: link.handle({**S, "op": "save", "pass": "lost"}); raise SystemExit("must fail")
except OSError: assert vault.entries[0]["pass"] == "new-pw"                                # nothing half saved
link.save = real; vault.entries[0]["pass"] = "S3gret!"
box["v"] = None; assert err(**G) == err(op="pair", code="1") == err(**{**S, "op": "save", "pass": "x"}) == "locked"
box["v"] = vt.Vault.open(vt.vault_path(), "tomato lantern bicycle orbit"); assert link.handle(G)["ok"]           # still connected after a restart
box["v"].data["browsers"] = [5, {"id": 1}, *box["v"].data["browsers"]]; assert len(link.browsers()) == 1
link.disconnect(link.browsers()[0]["id"]); assert err(**G) == "not_connected"
print("requests: OK")

# 3. the pipe and the real host program
def host(*msgs):
    raw = b"".join(struct.pack("=I", len(x)) + x for x in (json.dumps(q).encode() for q in msgs))
    p = subprocess.run([sys.executable, "-I", str(ROOT / "nss_host.py")], input=raw, capture_output=True, timeout=30)
    out, b = [], p.stdout
    while b:
        n = struct.unpack("=I", b[:4])[0]; out.append(json.loads(b[4:4 + n])); b = b[4 + n:]
    return out
assert host({"op": "list"}) == [{"ok": False, "error": "not_running"}]
link.start(); run = True
def pump():
    while run: link.poll(); time.sleep(0.01)
threading.Thread(target=pump, daemon=True).start()
info = json.loads((home / "b" / "link.json").read_text())
if os.name != "nt":
    assert stat.S_IMODE((home / "b").stat().st_mode) == 0o700 and stat.S_IMODE((home / "b" / "link.json").stat().st_mode) == 0o600
try:
    Client(info["address"], authkey=b"wrong"); raise SystemExit("wrong key accepted")
except AuthenticationError:
    pass
code = link.new_code(); tok = host({"op": "pair", "code": code, "name": "Edge"})[0]["token"]
out = host({"op": "list", "token": tok, "host": "github.com"}, {"op": "nope", "token": tok, "host": "github.com"}, [1])
assert "theme" not in out[0] and out[0]["accounts"][0]["pasta"] in bl.sync.PASTA and 0 <= out[0]["accounts"][0]["color"] < len(bl.sync.COLORS)
assert out[0]["accounts"][0]["user"] == "mario" and out[1]["error"] == out[2]["error"] == "bad_request"
c = Client(info["address"], authkey=bytes.fromhex(info["key"])); c.send_bytes(b"\xff not json"); assert json.loads(c.recv_bytes())["error"] == "bad_request"
try: c.send_bytes(b"x" * 100_000); c.recv_bytes(); raise SystemExit("oversized request accepted")
except (EOFError, OSError): pass
assert host({"op": "list", "token": tok, "host": "github.com"})[0]["ok"]                    # still alive after all that
still = Client(info["address"], authkey=bytes.fromhex(info["key"])); ask = json.dumps({"op": "list", "token": tok, "host": "github.com"}).encode()
still.send_bytes(ask); assert json.loads(still.recv_bytes())["ok"]
link.stop(); still.send_bytes(ask)                                                          # turned off: an open connection gets no more answers
try: still.recv_bytes(); raise SystemExit("answered after being turned off")
except (EOFError, OSError): pass
run = False; time.sleep(0.05)
assert host({"op": "list"}) == [{"ok": False, "error": "not_running"}] and not (home / "b" / "link.json").exists()
print("pipe and host program: OK")

# 4. registration with the browsers that are installed, and clean removal
if sys.platform.startswith("linux"):
    for d in (".config/google-chrome", ".config/BraveSoftware/Brave-Browser", ".config/microsoft-edge"): (home / d).mkdir(parents=True)
    bl.register()
    c = json.loads((home / ".config/BraveSoftware/Brave-Browser/NativeMessagingHosts/app.nss.vault.json").read_text())
    assert c["allowed_origins"] == [f"chrome-extension://{bl.CHROMIUM_ID}/"] and os.access(c["path"], os.X_OK)
    assert not (home / ".config/chromium").exists()
    bl.unregister(); assert not list(home.rglob("app.nss.vault.json")) and not pathlib.Path(c["path"]).exists()
    print("registration: OK")
print("BROWSER LINK: ALL OK")
