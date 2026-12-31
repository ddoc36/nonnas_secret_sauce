// Security regression tests for the app in docs/ (the same code runs inside the Android APK). See PENTEST.md.
// Run from the repository root:  node tests/security.mjs   (Node 20+, no install needed)
import { createRequire } from "node:module";
import { webcrypto } from "node:crypto";
import { deflateSync, crc32 } from "node:zlib";
const require = createRequire(import.meta.url);
const root = new URL("../docs/", import.meta.url);
globalThis.hashwasm = require(new URL("vendor/argon2.umd.min.js", root).pathname);
globalThis.atob ??= (s) => Buffer.from(s, "base64").toString("latin1");
const V = await import(new URL("vault.js", root));
const M = await import(new URL("match.js", root));
const ok = (c, m) => { if (!c) { console.error("FAILED: " + m); process.exit(1); } };

const PW = "tomato lantern bicycle orbit";
let text; const v = await V.Vault.create(PW, V.newSecret(), V.newRecoveryCodes(), async (x) => { text = x; });
v.entries.push({ site: "Bank", user: "u", pass: "p", logo: null }); await v.save();
const good = JSON.parse(text);
const open = async (blob) => {
  const t0 = Date.now();
  try { await V.Vault.open(typeof blob === "string" ? blob : JSON.stringify(blob), PW, async () => {}); return "opened"; }
  catch (e) { ok(Date.now() - t0 < 5000, "a crafted file must not make NSS hang"); return e instanceof V.BadCredentials ? "bad" : `err:${e.message}`; }
};
const flip = (b64) => { const b = Buffer.from(b64, "base64"); b[3] ^= 1; return b.toString("base64"); };

// 1. tampering is detected; absurd Argon2 settings are refused before any work
ok(await open({ ...good, data: flip(good.data) }) === "bad", "flipped ciphertext");
ok(await open({ ...good, nonce: flip(good.nonce) }) === "bad", "flipped nonce");
ok(await open({ ...good, kdf: { t: 1, m: 8192, p: 1 } }) === "bad", "weaker Argon2");
for (const kdf of [{ t: 3, m: 67108864, p: 4 }, { t: 1000, m: 65536, p: 4 }, { t: "3", m: 1, p: 1 }]) ok(await open({ ...good, kdf }) === "err:corrupted", JSON.stringify(kdf));
for (const junk of ["[1,2]", "<html>", JSON.stringify(good).slice(0, 50)]) ok((await open(junk)).startsWith("err:"), junk);
ok(await open({ ...good, wrap: flip(good.wrap) }) === "bad", "flipped password wrap (1.1)");
ok(await open({ ...good, rec: "x" }) === "err:corrupted" && await open({ ...good, rec: ["A".repeat(300)] }) === "err:corrupted", "bad recovery slots");
ok(await open({ ...good, rec: [...good.rec, ...good.rec, ...good.rec] }) === "err:corrupted", "at most 16 recovery slots");
ok(await V.Vault.openWithCode(text, "AAAA-AAAA-AAAA-AAAA", async () => {}).then(() => false, (e) => e instanceof V.BadCredentials), "a wrong recovery code is refused");
ok(await V.Vault.openWithCode(JSON.stringify({ ...good, rec: good.rec.map(flip) }), "AAAA-AAAA-AAAA-AAAA", async () => {}).then(() => false, (e) => e instanceof V.BadCredentials), "tampered recovery slots open nothing");
for (const rkdf of [{ t: 2, m: 67108864, p: 1 }, { t: 1000, m: 19456, p: 1 }, null]) ok(await open({ ...good, rkdf }) === "err:corrupted", "absurd Argon2 settings for the codes");
ok(await open({ ...good, v: 3 }) === "bad", "version 4 cannot be passed off as version 3");
ok(await open(good) === "opened", "original vault");
console.log("tampering: OK");

// 2. hostile content encrypted with the right password is cleaned (no crash, no image bomb, no prototype pollution)
const raw = await V.vaultKeyFor(JSON.stringify(good), PW);        // 1.1: the random vault key, unwrapped with the password
const key = await webcrypto.subtle.importKey("raw", raw, "AES-GCM", false, ["encrypt"]);
const png = (w, h) => {
  const chunk = (t, d) => { const len = Buffer.alloc(4); len.writeUInt32BE(d.length); const crc = Buffer.alloc(4); crc.writeUInt32BE(crc32(Buffer.concat([Buffer.from(t), d])) >>> 0); return Buffer.concat([len, Buffer.from(t), d, crc]); };
  const ihdr = Buffer.alloc(13); ihdr.writeUInt32BE(w, 0); ihdr.writeUInt32BE(h, 4); ihdr[8] = 1;
  return Buffer.concat([Buffer.from([0x89, 0x50, 0x4e, 0x47, 0x0d, 0x0a, 0x1a, 0x0a]), chunk("IHDR", ihdr), chunk("IDAT", deflateSync(Buffer.alloc(Math.min(h, 2000) * (1 + Math.ceil(w / 8))))), chunk("IEND", Buffer.alloc(0))]).toString("base64");
};
const data = JSON.parse(JSON.stringify({ totp: "JBSWY3DPEHPK3PXP", last_step: "x", recovery: "no", entries: [null, 5, [1],
  { site: 7, user: null, pass: { a: 1 }, logo: 12, url: 3, dish: ["x"] }, { site: "Bomb", user: "u", pass: "p", logo: png(30000, 30000) },
  { site: "Ok", user: "u", pass: "p", logo: png(100, 100) }] }).replace('"site":"Ok"', '"__proto__":{"admin":true},"site":"Ok"'));
const nonce = webcrypto.getRandomValues(new Uint8Array(12));
const ct = await webcrypto.subtle.encrypt({ name: "AES-GCM", iv: nonce, additionalData: new TextEncoder().encode("nss-vault-v4") }, key, new TextEncoder().encode(JSON.stringify(data)));
const h = await V.Vault.open(JSON.stringify({ ...good, nonce: Buffer.from(nonce).toString("base64"), data: Buffer.from(ct).toString("base64") }), PW, async () => {});
ok(h.entries.map((e) => e.site).join() === ",Bomb,Ok" && h.entries.every((e) => typeof e.pass === "string"), "entries cleaned");
ok(h.entries[1].logo === null && h.entries[2].logo !== null, "image bomb dropped, real icon kept");
ok(({}).admin === undefined && h.entries[2].admin === undefined, "no prototype pollution");
console.log("hostile vault content: OK");

// 3. autofill never offers a login on a look-alike site
for (const [s, page] of [["github.com", "github.com.evil.net"], ["github.com", "evilgithub.com"], ["github.com", "xn--gthub-cta.com"], ["github.com", "github.com@evil.net"],
  ["bank.example.co.uk", "evil.co.uk"], ["alice.github.io", "evil.github.io"], ["github.io", "evil.github.io"], ["netlify.app", "phish.netlify.app"],
  ["accounts.google.com", "mail.google.com"], ["paypal.com", "paypal.com-login.info"], ["1.2.3.4", "1.2.3.40"]]) ok(!M.siteMatches(s, page), `look-alike ${page}`);
for (const [s, page] of [["github.com", "github.com"], ["github.com", "gist.github.com"], ["https://GitHub.com/login", "github.com"], ["alice.github.io", "alice.github.io"]]) ok(M.siteMatches(s, page), `real ${page}`);
console.log("autofill look-alike sites: OK");

// 4. easy master passwords are refused; random words and generated passwords are accepted
for (const weak of ["Margherita2024!", "Juventus1897!!", "P@ssw0rd123456", "CiaoAmore2024!", "MarioRossi2024!", "aaaaaaaaaaaaaaa", "123456789012"]) ok(V.passwordWeakness(weak), weak);
for (const strong of ["tomato lantern bicycle orbit", "Xk9#mQ2v!rTz7pLw", "v8Tq-2mWz-pL4r-K9xs"]) ok(!V.passwordWeakness(strong), strong);
for (let i = 0; i < 2000; i++) ok(!V.passwordWeakness(V.generatePassword()), "generated password refused");
ok(V.MIN_PASSWORD === 10 && !V.passwordWeakness("q7Hk2LmP9x") && V.passwordWeakness("q7Hk2LmP9") === "short", "minimum is 10 characters");
console.log("master password strength: OK");
// a login saved from a website: the same name or email updates the account that is there, whatever its title
const E = [{ site: "Work", user: "nina@example.com", pass: "old", url: "example.com" }, { site: "Other", user: "nina@example.com", pass: "z", url: "example.org" }, { site: "Shop", user: "nina@example.com", pass: "older", url: "shop.example.com" }];
const F = (host, user, pass) => M.findLogin(E, host, user, pass);
ok(F("example.com", "nina@example.com", "new").state === "changed" && F("example.com", "nina@example.com", "new").entry === E[0], "same email: update");
ok(F("shop.example.com", "nina@example.com", "new").entry === E[2], "that very website first");
ok(F("example.com", "nina@example.com", "old").state === "same" && F("example.com", "", "old").state === "same", "nothing to do");
ok(F("example.com", "luca@example.com", "old").state === "new" && F("example.net", "nina@example.com", "old").state === "new", "another person or website: a new account");
for (const u of ["Nina@Example.com", " nina@example.com ", "nina @example.com"]) ok(F("example.com", u, "new").entry === E[0] && M.cleanUser(u) === "nina@example.com", "the same email: " + u);
for (const u of ["nina@example.co", "nina.b@example.com", "nina"]) ok(F("example.com", u, "new").state === "new", "another account: " + u);
ok(M.cleanUser(" Mario Rossi ") === "Mario Rossi" && M.cleanUser("@Nick") === "@Nick" && M.cleanUser(null) === "", "a user name keeps its capitals");
console.log("save or update a login: OK");
console.log("SECURITY TESTS: ALL OK");
