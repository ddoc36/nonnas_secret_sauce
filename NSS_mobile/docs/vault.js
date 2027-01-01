/* NSS - cryptographic core for the browser (and Node).
 *
 * Uses the same format as vault.py, so the same vault.json opens on both the PC and the phone.
 *
 * Version 4 (NSS 1.2), built only from primitives that known quantum computer attacks do not break:
 *   {"v": 4, "kdf": {t, m, p}, "salt": b64, "wrap": b64, "rkdf": {t, m, p}, "rsalt": b64, "rec": [b64, ...],
 *    "nonce": b64, "data": b64}
 *   - "data" = AES-256-GCM(JSON with entries and TOTP secret) with a random 32-byte vault key (the DEK).
 *   - "wrap" = nonce(12) + AES-GCM(the DEK) with a key from Argon2id(master password, salt).
 *   - "rec"  = one item per recovery code: nonce(12) + AES-GCM(the DEK) with a key from Argon2id(code, rsalt).
 *              A code has 28 random characters (about 138 bits): even a quantum search (Grover), which halves the
 *              bits, leaves about 2^69 Argon2id runs. The salt is shared, so trying a code costs one Argon2id run.
 *   Changing the password only rewraps the DEK; a recovery code can set a new password.
 * Version 3 (NSS 1.1): "rec" = salt(16) + nonce(12) + AES-GCM(the DEK) with SHA-256("nss-v3-recovery" + salt + code),
 *   and codes of 16 characters (about 79 bits).
 * Version 2 (NSS 1.0): {"v": 2, "kdf", "salt", "nonce", "data"}, the data key came straight from the password.
 * Versions 2 and 3 still open. upgrade(password), called after a complete login, turns them into version 4 with a new
 * vault key and new recovery codes.
 * Requires hashwasm.argon2id (vendor/argon2.umd.min.js) already loaded as a global.
 */
import * as sync from "./sync.js";
export const MIN_PASSWORD = 10;
export const ISSUER = "NSS";
const KDF = { t: 3, m: 65536, p: 4 };               // Argon2id: 3 passes, 64 MiB, 4 lanes
const AAD = new TextEncoder().encode("dnm-vault-v2");           // version 2 data
const RKDF = { t: 2, m: 19456, p: 1 };              // Argon2id for the recovery codes: 2 passes, 19 MiB
const CODE_LENGTH = 28;
const AAD4 = new TextEncoder().encode("nss-vault-v4");          // version 4 data
const AAD_PW4 = new TextEncoder().encode("nss-v4-wrap-pw");
const AAD_RC4 = new TextEncoder().encode("nss-v4-wrap-rc");
const AAD3 = new TextEncoder().encode("nss-vault-v3");          // version 3 data
const AAD_PW = new TextEncoder().encode("nss-v3-wrap-pw");
const AAD_RC = new TextEncoder().encode("nss-v3-wrap-rc");
const MAX_CODES = 16;
const TOTP_STEP = 30;
const RECOVERY_ALPHABET = "ABCDEFGHJKMNPQRSTUVWXYZ23456789";   // no I, L, O, 0, 1
const B32 = "ABCDEFGHIJKLMNOPQRSTUVWXYZ234567";

export class VaultError extends Error {}
export class BadCredentials extends VaultError {}

const te = new TextEncoder();
const td = new TextDecoder();
const subtle = () => globalThis.crypto.subtle;

// --- utilities ---------------------------------------------------------------
export function toB64(bytes) {
  let s = "";
  for (let i = 0; i < bytes.length; i += 0x8000) s += String.fromCharCode.apply(null, bytes.subarray(i, i + 0x8000));
  return btoa(s);
}

export function fromB64(str) {
  const s = atob(str);
  const out = new Uint8Array(s.length);
  for (let i = 0; i < s.length; i++) out[i] = s.charCodeAt(i);
  return out;
}

function randBytes(n) {
  return globalThis.crypto.getRandomValues(new Uint8Array(n));
}

function randInt(n) {                                // random integer in [0, n) without bias
  const limit = Math.floor(0x100000000 / n) * n;
  const a = new Uint32Array(1);
  do globalThis.crypto.getRandomValues(a); while (a[0] >= limit);
  return a[0] % n;
}

function safeEqual(a, b) {
  if (a.length !== b.length) return false;
  let diff = 0;
  for (let i = 0; i < a.length; i++) diff |= a.charCodeAt(i) ^ b.charCodeAt(i);
  return diff === 0;
}

async function sha256Hex(text) {
  const h = new Uint8Array(await subtle().digest("SHA-256", te.encode(text)));
  return Array.from(h, (b) => b.toString(16).padStart(2, "0")).join("");
}

// --- TOTP (Microsoft/Google Authenticator) -----------------------------------
export function newSecret() {
  const bytes = randBytes(20);                       // 160 bits -> 32 base32 characters
  let bits = 0, value = 0, out = "";
  for (const b of bytes) {
    value = (value << 8) | b;
    bits += 8;
    while (bits >= 5) { out += B32[(value >>> (bits - 5)) & 31]; bits -= 5; }
  }
  return out;
}

function base32Decode(str) {
  let bits = 0, value = 0;
  const out = [];
  for (const c of str.replace(/[\s=]/g, "").toUpperCase()) {
    const i = B32.indexOf(c);
    if (i < 0) throw new VaultError("invalid_secret");
    value = (value << 5) | i;
    bits += 5;
    if (bits >= 8) { out.push((value >>> (bits - 8)) & 255); bits -= 8; }
  }
  return new Uint8Array(out);
}

export async function totpAtStep(secret, step) {     // 6-digit code for a given 30 s interval
  const key = await subtle().importKey("raw", base32Decode(secret), { name: "HMAC", hash: "SHA-1" }, false, ["sign"]);
  const msg = new ArrayBuffer(8);
  new DataView(msg).setBigUint64(0, BigInt(step));
  const h = new Uint8Array(await subtle().sign("HMAC", key, msg));
  const o = h[19] & 15;
  const n = ((h[o] & 127) << 24) | (h[o + 1] << 16) | (h[o + 2] << 8) | h[o + 3];
  return String(n % 1000000).padStart(6, "0");
}

export function provisioningUri(secret) {
  const issuer = encodeURIComponent(ISSUER);
  return `otpauth://totp/${issuer}:Vault?secret=${secret}&issuer=${issuer}`;
}

export async function verifyCode(secret, code) {     // plain check (initial confirmation)
  code = code.trim().replace(/\s/g, "");
  if (!/^\d{6}$/.test(code)) return false;
  const now = Math.floor(Date.now() / 1000 / TOTP_STEP);
  for (const step of [now - 1, now, now + 1]) {
    if (safeEqual(await totpAtStep(secret, step), code)) return true;
  }
  return false;
}

/** Recovery codes: 28 characters in seven groups, e.g. K7QM-2XRA-9PDT-W4HN-C6TB-Y3FE-M8JS. */
export function newRecoveryCodes(n = 8) {
  const limit = 248;                                 // 31 * 8: discard bytes that would introduce bias
  const one = () => {
    let raw = "";
    while (raw.length < CODE_LENGTH) {
      for (const b of randBytes(40)) if (b < limit && raw.length < CODE_LENGTH) raw += RECOVERY_ALPHABET[b % 31];
    }
    return raw.match(/.{4}/g).join("-");
  };
  return Array.from({ length: n }, one);
}

export const normCode = (code) => String(code).toUpperCase().replace(/[-\s]/g, "");
const hashCode = (code) => sha256Hex(normCode(code));   // version 2 only

// --- Random password ----------------------------------------------------------
// Common words and names that attackers try first (with numbers and symbols added). Same list in the desktop app.
const COMMON = new Set("abc abcdef admin administrator agosto alessandro alessia alice amazon amore amoremio andrea angel angelo anna antonio apple april aprile asdf asdfgh august aurora autumn autunno azerty baby barbara baseball batman beatrice bianchi bologna bruno calcio carbonara carlo cassaforte chiara ciao ciaociao ciccio claudio colombo computer conti cristina cristo daniele davide december dicembre diego dio dragon edoardo elena elisa emanuele emma enrico esposito estate fabio facebook famiglia febbraio february federica federico ferrari filippo firenze football forza francesca francesco franco freedom gabriele gallo gennaio genova giacomo ginevra giorgio giovanna giovanni giugno giulia giuseppe god google greco hello honey ilaria ilove iloveyou instagram inter internet inverno italia jacopo january jesus july june juve juventus lamborghini lasagna lasagne laura lazio leonardo letmein lorenzo love lover luca luglio luigi maggio mamma march marco mare margherita maria marino mario martina marzo massimo master matteo mattia may michele microsoft milan milano monica monkey napoli netflix nicola nonna november novembre nss october ottobre palermo paola paolo papa papera pasquale passw0rd password passwort pasta pietro pizza pokemon primavera princess qwerty qwertyuiop qwertz riccardo ricci roberta roberto roma romano rosa rossi russo salvatore samsung sara secret segreto september sergio settembre shadow silvia simona simone soccer sofia sole spring starwars stefano stella summer sunshine superman teresa tesoro tiramisu tommaso topolino torino trustno valentina valeria vault venezia vincenzo welcome whatever winter zxcvbn".split(" "));
const LEET = { 0: "o", 1: "i", 3: "e", 4: "a", 5: "s", 7: "t", "@": "a", $: "s" };

/**
 * Why a new Master Password is too easy to guess, or "" if it is fine. Found in the security test: "Margherita2024!"
 * (a common word + a year + a symbol) fell in 4 seconds to a small dictionary. Same rules in the desktop app.
 */
export function passwordWeakness(pw) {
  if (pw.length < MIN_PASSWORD) return "short";
  const lower = pw.toLowerCase();
  if (new Set(lower).size < 6) return "repeated";
  const core = lower.replace(/^[^a-z]+|[^a-z]+$/g, "");             // numbers and symbols around the word go
  const letters = [...core].map((c) => LEET[c] ?? c).join("").replace(/[^a-z]/g, "");   // p@ssw0rd -> password
  const extra = pw.length - letters.length;
  const isCommon = (w) => COMMON.has(w);
  const twoCommon = (w) => [...Array(w.length).keys()].some((i) => i > 1 && isCommon(w.slice(0, i)) && isCommon(w.slice(i)));
  if ((letters.length <= 3 || isCommon(letters) || twoCommon(letters)) && extra <= 8) return "common";
  for (const seq of ["0123456789", "1234567890", "abcdefghijklmnopqrstuvwxyz", "qwertyuiop", "asdfghjkl", "zxcvbnm"]) {
    for (let i = 0; i + 6 <= seq.length; i++) if (lower.includes(seq.slice(i, i + 6)) && pw.length < 16) return "sequence";
  }
  return "";
}

export function generatePassword(length = 20) {
  const ambiguous = "Il1O0o";
  const groups = ["abcdefghijklmnopqrstuvwxyz", "ABCDEFGHIJKLMNOPQRSTUVWXYZ", "0123456789", "!@#$%^&*"]
    .map((g) => [...g].filter((c) => !ambiguous.includes(c)).join(""));
  const pool = groups.join("");
  const chars = groups.map((g) => g[randInt(g.length)]);          // at least one character per group
  while (chars.length < Math.max(length, 12)) chars.push(pool[randInt(pool.length)]);
  for (let i = chars.length - 1; i > 0; i--) {                   // shuffle (Fisher-Yates)
    const j = randInt(i + 1);
    [chars[i], chars[j]] = [chars[j], chars[i]];
  }
  return chars.join("");
}

// --- Vault ---------------------------------------------------------------------
async function deriveRaw(password, salt, kdf) {
  return globalThis.hashwasm.argon2id({
    password, salt, parallelism: kdf.p, iterations: kdf.t, memorySize: kdf.m, hashLength: 32, outputType: "binary",
  });
}
const importRaw = (raw) => subtle().importKey("raw", raw, "AES-GCM", false, ["encrypt", "decrypt"]);
async function deriveKey(password, salt, kdf) { return importRaw(await deriveRaw(password, salt, kdf)); }

async function gcm(key, iv, data, aad) { return new Uint8Array(await subtle().encrypt({ name: "AES-GCM", iv, additionalData: aad }, key, data)); }
async function ungcm(key, iv, data, aad) { return new Uint8Array(await subtle().decrypt({ name: "AES-GCM", iv, additionalData: aad }, key, data)); }
const cat = (...parts) => { const o = new Uint8Array(parts.reduce((n, p) => n + p.length, 0)); let i = 0; for (const p of parts) { o.set(p, i); i += p.length; } return o; };

const dataAad = (v) => (v === 4 ? AAD4 : v === 3 ? AAD3 : AAD);
const pwAad = (v) => (v === 4 ? AAD_PW4 : AAD_PW);

// version 3 (NSS 1.1) recovery items
async function codeKey(salt, code) {
  const h = new Uint8Array(await subtle().digest("SHA-256", cat(te.encode("nss-v3-recovery"), salt, te.encode(normCode(code)))));
  return importRaw(h);
}
async function wrapWithCode(dek, code) {
  const salt = randBytes(16), iv = randBytes(12);
  return toB64(cat(salt, iv, await gcm(await codeKey(salt, code), iv, dek, AAD_RC)));
}
/** The DEK if this code matches one item of "rec" (returns [dek, index]), or null. */
async function unwrapWithCode(rec, code) {
  for (let i = 0; i < rec.length; i++) {
    let b;
    try { b = fromB64(rec[i]); } catch { continue; }
    if (b.length !== 16 + 12 + 48) continue;
    try { return [await ungcm(await codeKey(b.subarray(0, 16), code), b.subarray(16, 28), b.subarray(28), AAD_RC), i]; } catch { /* not this one */ }
  }
  return null;
}

// version 4 recovery items
const slowCodeKey = (code, rsalt, rkdf) => deriveKey(normCode(code) || "-", rsalt, rkdf);      // hash-wasm refuses an empty password
async function wrapWithCode4(dek, code, rsalt, rkdf) {
  const iv = randBytes(12);
  return toB64(cat(iv, await gcm(await slowCodeKey(code, rsalt, rkdf), iv, dek, AAD_RC4)));
}
async function unwrapWithCode4(rec, code, rsalt, rkdf) {
  const key = await slowCodeKey(code, rsalt, rkdf);
  for (let i = 0; i < rec.length; i++) {
    let b;
    try { b = fromB64(rec[i]); } catch { continue; }
    if (b.length !== 12 + 48) continue;
    try { return [await ungcm(key, b.subarray(0, 12), b.subarray(12), AAD_RC4), i]; } catch { /* not this one */ }
  }
  return null;
}

/**
 * The 32-byte key that opens this vault.json (for fingerprint unlock on Android: the app keeps it encrypted by a key in
 * the phone's secure hardware). Versions 3 and 4: the vault key (DEK); version 2: the key from the password.
 * Throws BadCredentials if the password is wrong.
 */
export async function vaultKeyFor(text, password) {
  const blob = parseBlob(text);
  let raw;
  if (blob.v === 2) raw = await deriveRaw(password, fromB64(blob.salt), blob.kdf);
  else {
    const w = fromB64(blob.wrap);
    try { raw = await ungcm(await deriveKey(password, fromB64(blob.salt), blob.kdf), w.subarray(0, 12), w.subarray(12), pwAad(blob.v)); }
    catch { throw new BadCredentials("Invalid credentials."); }
  }
  await Vault.openWithKey(text, raw, async () => {});     // proves the key is right before anyone stores it
  return raw;
}

/** Checks the structure of a vault.json (no password needed). Returns the object or throws VaultError. */
export function parseBlob(text) {
  let blob;
  try { blob = JSON.parse(text); } catch { throw new VaultError("not_vault"); }
  if (!blob || ![2, 3, 4].includes(blob.v)) throw new VaultError("wrong_version");
  const sane = (k) => k && Number.isInteger(k.t) && Number.isInteger(k.m) && Number.isInteger(k.p)
    && k.t >= 1 && k.t <= 10 && k.m >= 8 && k.m <= 262144 && k.p >= 1 && k.p <= 16;   // rejects absurd parameters (max 256 MiB)
  if (!sane(blob.kdf) || ["salt", "nonce", "data"].some((f) => typeof blob[f] !== "string")) {
    throw new VaultError("corrupted");
  }
  if (blob.v === 4 && (!sane(blob.rkdf) || typeof blob.rsalt !== "string" || blob.rsalt.length > 200)) throw new VaultError("corrupted");
  if (blob.v >= 3 && (typeof blob.wrap !== "string" || blob.wrap.length > 200 || !Array.isArray(blob.rec)
      || blob.rec.length > MAX_CODES || blob.rec.some((r) => typeof r !== "string" || r.length > 200))) {
    throw new VaultError("corrupted");
  }
  return blob;
}

/**
 * True for a base64 PNG of at most 1024x1024 pixels. NSS stores icons as 100x100 PNGs; anything else (an "image bomb"
 * of 50 000 x 50 000 pixels hidden in a small file of an imported vault) is dropped instead of being decoded.
 */
function smallPng(b64) {
  if (typeof b64 !== "string" || b64.length > 400000 || !/^[A-Za-z0-9+/=]+$/.test(b64)) return false;
  let head;
  try { head = atob(b64.slice(0, 32)); } catch { return false; }
  if (head.slice(0, 8) !== "\x89PNG\r\n\x1a\n" || head.slice(12, 16) !== "IHDR") return false;
  const num = (i) => ((head.charCodeAt(i) << 24) | (head.charCodeAt(i + 1) << 16) | (head.charCodeAt(i + 2) << 8) | head.charCodeAt(i + 3)) >>> 0;
  return num(16) >= 1 && num(20) >= 1 && num(16) <= 1024 && num(20) <= 1024;
}

/** Keeps only well-formed accounts (text fields must be text), so a hand-edited or crafted vault cannot break the app. */
function cleanEntries(list) {
  const str = (v) => (typeof v === "string" ? v : "");
  return list.filter((e) => e && typeof e === "object" && !Array.isArray(e)).map((e) => {
    const c = { ...e, site: str(e.site), user: str(e.user), pass: str(e.pass) };
    c.logo = smallPng(e.logo) ? e.logo : null;
    for (const f of ["url", "dish"]) if (f in c && typeof c[f] !== "string") delete c[f];
    sync.clean(c);
    return c;
  });
}

export class Vault {
  constructor(fields) { Object.assign(this, { rec: [], newCodes: null }, fields); this._remember(); }

  /** Notes how the accounts are now: save() compares them with this to know what was changed and what was deleted. */
  _remember() {
    this.data.gone ??= {};
    this._seen = new Map(this.entries.filter((e) => e.id).map((e) => [e.id, sync.canon(e)]));
  }
  /** Dates the accounts that were changed and notes the deleted ones, for Google Drive. */
  _date() {
    for (const e of this.entries) {
      sync.clean(e);
      if (e.id && this._seen.get(e.id) !== sync.canon(e)) e.mod = Math.max(Date.now(), (e.mod ?? 0) + 1);
    }
    const here = new Set(this.entries.map((e) => e.id));
    for (const i of this._seen.keys()) if (!here.has(i)) this.data.gone[i] = Date.now();
    this._remember();
  }
  async _stamp() {
    this._date();
    await sync.fill(this.entries, false);
    this._date();
  }
  /** The password, the Authenticator or the recovery codes changed: the newest ones win on every device. */
  _newHead() { this.data.head = Math.max(Date.now(), (this.data.head ?? 0) + 1); }

  get entries() { return this.data.entries; }
  /** How many recovery codes still work. */
  get recoveryLeft() { return this.v >= 3 ? this.rec.length : this.data.recovery?.length ?? 0; }

  /** save(text) is called on every save with the encrypted vault.json. Returns the vault; codes go in recoveryCodes. */
  static async create(password, secret, recoveryCodes, save) {
    const dekRaw = randBytes(32);
    const vault = new Vault({ v: 4, dekRaw, key: await importRaw(dekRaw), kdf: { ...KDF }, data: { totp: secret, last_step: 0, entries: [], gone: {} }, _save: save });
    await vault._wrapPassword(password);
    await vault._setCodes(recoveryCodes);
    await vault.save();
    return vault;
  }

  /** Opens with the master password. An older vault stays as it is: see upgrade(). */
  static async open(text, password, save) {
    const blob = parseBlob(text);
    let salt;
    try { salt = fromB64(blob.salt); } catch { throw new VaultError("corrupted"); }
    const pwKey = await deriveKey(password, salt, blob.kdf);
    if (blob.v === 2) return Vault._decrypt(blob, pwKey, save, null);
    let dekRaw;
    try {
      const w = fromB64(blob.wrap);
      dekRaw = await ungcm(pwKey, w.subarray(0, 12), w.subarray(12), pwAad(blob.v));
    } catch { throw new BadCredentials("Invalid credentials."); }
    return Vault._decrypt(blob, await importRaw(dekRaw), save, dekRaw);
  }

  /** Opens with the 32-byte key itself (fingerprint unlock): no Argon2, so it is instant. */
  static async openWithKey(text, raw, save) {
    const blob = parseBlob(text);
    if (!(raw instanceof Uint8Array) || raw.length !== 32) throw new BadCredentials("Invalid credentials.");
    return Vault._decrypt(blob, await importRaw(raw), save, blob.v >= 3 ? raw : null);
  }

  /**
   * "I forgot my password": opens the vault with a recovery code (not in version 2). Nothing is changed yet: the app then checks
   * the Authenticator code (or a second recovery code) and calls finishRecovery(newPassword).
   */
  static async openWithCode(text, code, save) {
    const blob = parseBlob(text);
    if (blob.v < 3) throw new VaultError("no_recovery");
    let hit;
    try { hit = blob.v === 4 ? await unwrapWithCode4(blob.rec, code, fromB64(blob.rsalt), blob.rkdf) : await unwrapWithCode(blob.rec, code); }
    catch { throw new VaultError("corrupted"); }
    if (!hit) throw new BadCredentials("Invalid credentials.");
    const vault = await Vault._decrypt(blob, await importRaw(hit[0]), save, hit[0]);
    vault.pendingCodes = [normCode(code)];
    return vault;
  }

  /** True if this is a second, different recovery code of the vault (for "I lost the password and the Authenticator"). */
  async checkSecondCode(code) {
    if (!this.pendingCodes || this.pendingCodes.includes(normCode(code))) return false;
    const hit = await this._findCode(code);
    if (!hit || !safeEqual(toB64(hit[0]), toB64(this.dekRaw))) return false;
    this.pendingCodes.push(normCode(code));
    return true;
  }

  /** Sets the new password and uses up the recovery code(s) that opened the vault. Returns how many codes are left.
   *  A version 3 vault becomes version 4 here: its new codes are in newCodes, to show once. */
  async finishRecovery(newPassword) {
    if (this.v < 4) {
      this.pendingCodes = null;
      await this.upgrade(newPassword);
      return this.rec.length;
    }
    for (const c of this.pendingCodes ?? []) {
      const hit = await this._findCode(c);
      if (hit) this.rec.splice(hit[1], 1);
    }
    this.pendingCodes = null;
    await this._wrapPassword(newPassword);
    await this.save();
    return this.rec.length;
  }

  static async _decrypt(blob, key, save, dekRaw) {
    let nonce, ct;
    try { [nonce, ct] = [blob.nonce, blob.data].map(fromB64); }
    catch { throw new VaultError("corrupted"); }
    let plain;
    try { plain = await subtle().decrypt({ name: "AES-GCM", iv: nonce, additionalData: dataAad(blob.v) }, key, ct); }
    catch { throw new BadCredentials("Invalid credentials."); }
    let data;
    try { data = JSON.parse(td.decode(plain)); } catch { data = null; }
    if (!data || !Array.isArray(data.entries) || typeof data.totp !== "string") {
      throw new VaultError("unreadable");
    }
    if (blob.v === 2) data.recovery = Array.isArray(data.recovery) ? data.recovery.filter((c) => typeof c === "string") : [];
    else delete data.recovery;
    data.last_step = Number.isInteger(data.last_step) ? data.last_step : 0;
    data.entries = cleanEntries(data.entries);
    await sync.fill(data.entries, true);
    data.gone = sync.cleanGone(data.gone);
    if (!Number.isSafeInteger(data.head) || data.head < 0) data.head = 0;
    const f = { v: blob.v, key, kdf: blob.kdf, data, _save: save, dekRaw };
    if (blob.v === 2) f.salt = fromB64(blob.salt);
    else Object.assign(f, { salt: fromB64(blob.salt), wrap: blob.wrap, rec: [...blob.rec] });
    if (blob.v === 4) Object.assign(f, { rsalt: fromB64(blob.rsalt), rkdf: blob.rkdf });
    return new Vault(f);
  }

  async _wrapPassword(password) {
    this._newHead();
    this.salt = randBytes(16);
    this.kdf = { ...KDF };
    const iv = randBytes(12);
    this.wrap = toB64(cat(iv, await gcm(await deriveKey(password, this.salt, this.kdf), iv, this.dekRaw, pwAad(this.v))));
  }

  /** Replaces all the recovery codes. */
  async _setCodes(codes) {
    this._newHead();
    if (this.v === 3) { this.rec = await Promise.all(codes.map((c) => wrapWithCode(this.dekRaw, c))); return; }
    this.rsalt = randBytes(16);
    this.rkdf = { ...RKDF };
    const rec = [];
    for (const c of codes) rec.push(await wrapWithCode4(this.dekRaw, c, this.rsalt, this.rkdf));
    this.rec = rec;
  }

  _findCode(code) { return this.v === 4 ? unwrapWithCode4(this.rec, code, this.rsalt, this.rkdf) : unwrapWithCode(this.rec, code); }

  /**
   * Turns a vault of NSS 1.0 or 1.1 into version 4: new vault key, new password wrap, 8 new recovery codes (returned and
   * kept in newCodes, to show once). Call it only after the whole login has succeeded, so the codes are always shown.
   * The vault key changes too: a copy of the old file and an old code cannot open what is saved from now on.
   * The password must be the current one (or, in finishRecovery, the new one). A stored fingerprint key stops working.
   */
  async upgrade(password) {
    const { recovery, ...data } = this.data;
    const dekRaw = randBytes(32), codes = newRecoveryCodes();
    const next = new Vault({ v: 4, dekRaw, key: await importRaw(dekRaw), kdf: { ...KDF }, data, _save: this._save });
    await next._wrapPassword(password);
    await next._setCodes(codes);
    await next.save();                               // if saving fails, this vault is still the old one
    Object.assign(this, next, { newCodes: codes });
    return codes;
  }

  // -- Google Drive: the file there is a normal vault.json, without what belongs to one computer only ("drive", "browsers")
  /** Ties the outer part of the file (password and recovery codes) to the encrypted part: nobody can put an old one back. */
  _headDigest() {
    const { t, m, p } = this.kdf, r = this.rkdf;
    const py = (v) => JSON.stringify(v).replace(/,/g, ", ").replace(/:/g, ": ");      // exactly the text that vault.py makes
    return sha256Hex(`[${py({ m, p, t })}, ${py(toB64(this.salt))}, ${py(this.wrap)}, ${py({ m: r.m, p: r.p, t: r.t })}, ${py(toB64(this.rsalt))}, [${this.rec.map(py).join(", ")}]]`);
  }
  async syncText() {
    const { drive, browsers, ...data } = this.data;
    return this.toText({ ...data, head_digest: await this._headDigest() });
  }
  syncState() { return sync.state(this.data); }

  /** Puts the copy from Google Drive together with this vault. Returns {changed: this vault changed, remote: what that copy held}.
   *  BadCredentials: that copy has another key (it belongs to another vault, see adopt). */
  async mergeText(text) {
    const blob = parseBlob(text);
    if (blob.v !== 4) throw new BadCredentials("other vault");
    const other = await Vault._decrypt(blob, this.key, this._save, this.dekRaw), remote = other.syncState();
    return { changed: await this._merge(other), remote };
  }
  async _merge(other) {
    const before = this.syncState(), d = other.data;
    const digest = await other._headDigest();
    await this._stamp();                                     // what was just changed here and is still being saved
    const fresh = d.head > (this.data.head ?? 0) && d.head_digest === digest;
    Object.assign(this.data, sync.merge(this.data, d));      // no await from here on: nobody sees a half-merged vault
    if (fresh) {
      Object.assign(this.data, { head: d.head, totp: d.totp, last_step: d.last_step });
      for (const f of ["kdf", "salt", "wrap", "rkdf", "rsalt", "rec"]) this[f] = other[f];
    } else if (d.totp === this.data.totp) this.data.last_step = Math.max(this.data.last_step, d.last_step);   // a code is used up everywhere
    this._remember();
    return this.syncState() !== before;
  }
  /** This phone joins the vault on Google Drive (already opened with its password): the accounts are put together, and from now
   *  on the password, the Authenticator and the recovery codes are the ones of that vault. */
  async adopt(other) {
    const key = (e) => JSON.stringify([e.site.toLowerCase(), e.user, e.url ?? "", e.pass]);
    const same = new Map(other.entries.map((e) => [key(e), e.id])), here = new Set(this.entries.map((e) => e.id));
    for (const e of this.entries) {                          // the same account, written by hand on both: only one stays
      const twin = same.get(key(e));
      if (twin && !here.has(twin)) { e.id = twin; same.delete(key(e)); }
    }
    this.data.head = -1;
    Object.assign(this, { key: other.key, dekRaw: other.dekRaw });
    other.data.head = Math.max(other.data.head, 1);
    other.data.head_digest = await other._headDigest();      // it was opened with its password: no doubt about it
    await this._merge(other);
  }

  async toText(data = this.data) {
    const nonce = randBytes(12);
    const plain = te.encode(JSON.stringify(data.entries ? { ...data, entries: data.entries.map(sync.pack) } : data));
    if (this.v === 2) {                              // stays version 2 until upgrade()
      const ct = await gcm(this.key, nonce, plain, AAD);
      return JSON.stringify({ v: 2, kdf: this.kdf, salt: toB64(this.salt), nonce: toB64(nonce), data: toB64(ct) });
    }
    const ct = await gcm(this.key, nonce, plain, dataAad(this.v));
    const codes = this.v === 4 ? { rkdf: this.rkdf, rsalt: toB64(this.rsalt) } : {};
    return JSON.stringify({ v: this.v, kdf: this.kdf, salt: toB64(this.salt), wrap: this.wrap, ...codes, rec: this.rec, nonce: toB64(nonce), data: toB64(ct) });
  }

  /** One at a time and in order: an older version must never be written after a newer one. */
  save() {
    const run = async () => { await this._stamp(); await this._save(await this.toText()); };
    const now = (this._line ?? Promise.resolve()).then(run);
    this._line = now.catch(() => {});
    return now;
  }

  /** Changes the master password (not in version 2). The recovery codes and the fingerprint key keep working. */
  async changePassword(newPassword) {
    if (this.v < 3) throw new VaultError("no_recovery");
    await this._wrapPassword(newPassword);
    await this.save();
  }

  /** Makes 8 new recovery codes; the old ones stop working. Returns the codes, to show once. */
  async renewRecoveryCodes() {
    if (this.v < 3) throw new VaultError("no_recovery");
    const codes = newRecoveryCodes();
    await this._setCodes(codes);
    await this.save();
    return codes;
  }

  /** Accepts the code (±30 s tolerance) only once. */
  async checkTotp(code) {
    const step = await this.totpStep(code);
    if (!step) return false;
    this.data.last_step = step;                      // stops the same code being reused
    await this.save();
    return true;
  }
  /** The 30-second interval this code belongs to, 0 if it is wrong or was already used. */
  async totpStep(code) {
    code = code.trim().replace(/\s/g, "");
    if (!/^\d{6}$/.test(code)) return 0;
    const now = Math.floor(Date.now() / 1000 / TOTP_STEP);
    for (const step of [now - 1, now, now + 1]) {
      if (step > this.data.last_step && safeEqual(await totpAtStep(this.data.totp, step), code)) return step;
    }
    return 0;
  }

  /** Consumes a recovery code ("I lost my Authenticator"): returns how many are left, or null if invalid. */
  async useRecovery(code) {
    if (this.v >= 3) {
      const hit = await this._findCode(code);
      if (!hit || !safeEqual(toB64(hit[0]), toB64(this.dekRaw))) return null;
      this.rec.splice(hit[1], 1);
      this._newHead();
      await this.save();
      return this.rec.length;
    }
    const list = this.data.recovery;
    const h = await hashCode(code);
    const i = list.findIndex((s) => safeEqual(s, h));
    if (i < 0) return null;
    list.splice(i, 1);
    await this.save();
    return this.recoveryLeft;
  }

  async resetMfa(secret, recoveryCodes) {
    this.data.totp = secret;
    this.data.last_step = 0;
    this._newHead();
    if (this.v >= 3) await this._setCodes(recoveryCodes);
    else this.data.recovery = await Promise.all(recoveryCodes.map(hashCode));
    await this.save();
  }
}
