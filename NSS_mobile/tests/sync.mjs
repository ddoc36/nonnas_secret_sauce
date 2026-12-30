// Google Drive on the phone, without Google: the same merging as the desktop app, and files that both can read.
// Run from NSS_mobile:  node tests/sync.mjs
import { createRequire } from "node:module";
import { readFileSync } from "node:fs";
const require = createRequire(import.meta.url), root = new URL("../docs/", import.meta.url);
globalThis.hashwasm = require(new URL("vendor/argon2.umd.min.js", root).pathname);
const V = await import(new URL("vault.js", root)), S = await import(new URL("sync.js", root));
const ok = (c, m) => { if (!c) { console.error("FAILED: " + m); process.exit(1); } };
const same = (a, b) => S.sorted(a) === S.sorted(b), byId = (l) => [...l].sort((a, b) => (a.id < b.id ? -1 : 1));
const C = JSON.parse(readFileSync(new URL("../../NSS_desktop/tests/sync_cases.json", import.meta.url), "utf8"));

for (const c of C.merges) {
  const a = S.merge(structuredClone(c.mine), structuredClone(c.theirs)), b = S.merge(structuredClone(c.theirs), structuredClone(c.mine));
  ok(same(a, c.out), c.why); ok(same(byId(a.entries), byId(b.entries)) && same(a.gone, b.gone), c.why + " (other way round)");
}
for (const c of C.ranks) {
  const l = c.uses.map((n) => (n ? { use: { d: [n, 0] } } : {}));
  ok(same(S.ranking(l), c.out) && S.ranking(l, false).every(([, s]) => s === 0), "ranking " + c.uses);
}
const old = structuredClone(C.old); await S.fill(old, true); console.log("ids", JSON.stringify(old.map((e) => e.id)));
const bad = { id: 5, mod: -1, pasta: "ruota", color: 16, use: { a: [1], b: [1, 2], c: [true, 1] } }; S.clean(bad); ok(same(bad, { use: { b: [1, 2] } }), "crafted fields");

const PW = "tomato lantern bicycle orbit", none = async () => {};
const a = await V.Vault.create(PW, V.newSecret(), V.newRecoveryCodes(), none), b = await V.Vault.create("another long sentence 9", V.newSecret(), V.newRecoveryCodes(), none);
const add = (v, site) => { v.entries.push({ site, user: "u", pass: "p", logo: null }); return v.save(); };
await add(a, "Mail"); await add(b, "Mail"); await add(b, "Bank"); b.data.drive = { token: "x" };
const text = await a.syncText(); let other = false;
try { await b.mergeText(text); } catch (e) { other = e instanceof V.BadCredentials; } ok(other, "another vault is noticed");
await b.adopt(await V.Vault.open(text, PW, none)); ok(b.entries.length === 2 && b.data.totp === a.data.totp, "joined, no doubles");
await V.Vault.open(await b.toText(), PW, none);                                    // now with the password of the vault on Drive
await b.changePassword("a third long sentence 5"); const up = await b.syncText(); ok(!JSON.stringify((await V.Vault.open(up, "a third long sentence 5", none)).data).includes('"drive"'), "Google's part stays here");
ok((await a.mergeText(up)).changed && a.syncState() === b.syncState(), "same content after merging"); await V.Vault.open(await a.toText(), "a third long sentence 5", none);
a.entries.splice(a.entries.findIndex((e) => e.site === "Bank"), 1); await a.save(); await b.mergeText(await a.syncText()); ok(b.entries.length === 1, "a deleted account stays deleted");
const r = await b.mergeText(await a.syncText()); ok(!r.changed && r.remote === b.syncState(), "nothing left to do");
// files made by the desktop app, and back
if (process.argv[2]) {
  const f = JSON.parse(readFileSync(process.argv[2], "utf8")), pc = await V.Vault.open(f.text, f.password, none);
  ok(pc.data.head_digest === await pc._headDigest(), "the desktop app and the phone compute the same digest"); await add(pc, "From the phone");
  await pc.changePassword("the phone's new password 1"); console.log("text " + await pc.syncText());
}
console.log("PHONE SYNC: ALL OK");
