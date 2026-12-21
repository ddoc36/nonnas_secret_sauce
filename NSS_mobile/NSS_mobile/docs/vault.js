/* NSS - cryptographic core for the browser (and Node).
 *
 * Uses the same format as vault.py, so the same vault.json opens on both the PC and the phone.
 *
 * Version 3 (NSS 1.1):
 *   {"v": 3, "kdf": {t, m, p}, "salt": b64, "wrap": b64, "rec": [b64, ...], "nonce": b64, "data": b64}
 *   - "data" = AES-256-GCM(JSON with entries and TOTP secret) with a random 32-byte vault key (the DEK).
 *   - "wrap" = nonce(12) + AES-GCM(the DEK) with a key from Argon2id(master password, salt).
 *   - "rec"  = one item per recovery code: salt(16) + nonce(12) + AES-GCM(the DEK) with
 *              SHA-256("nss-v3-recovery" + salt + code). A code has 16 random characters (about 79 bits), so a
 *              fast hash is enough; each code can open the vault on its own, so it is as precious as the password.
 *   Changing the password only rewraps the DEK; a recovery code can set a new password.
 * Version 2 (NSS 1.0): {"v": 2, "kdf", "salt", "nonce", "data"}, the data key came straight from the password.
 *   It still opens; logging in with the password turns it into version 3 with new recovery codes.
 * Requires hashwasm.argon2id (vendor/argon2.umd.min.js) already loaded as a global.
 */
export const MIN_PASSWORD = 10;
export const ISSUER = "NSS";
const KDF = { t: 3, m: 65536, p: 4 };               // Argon2id: 3 passes, 64 MiB, 4 lanes
const AAD = new TextEncoder().encode("dnm-vault-v2");           // version 2 data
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

/** Recovery codes: 16 characters in four groups, e.g. K7QM-2XRA-9PDT-W4HN. */
export function newRecoveryCodes(n = 8) {
  const limit = 248;                                 // 31 * 8: discard bytes that would introduce bias
  const one = () => {
    let raw = "";
    while (raw.length < 16) {
      for (const b of randBytes(24)) if (b < limit && raw.length < 16) raw += RECOVERY_ALPHABET[b % 31];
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
  const groups = ["abcdefghijklmnopqrstuvwxyz", "ABCDEFGHIJKLMNOPQRSTUVWXYZ", "0123456789", "!@#$%^&*()-_=+[]{}|;:,.<>?"]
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

/**
 * The 32-byte key that opens this vault.json (for fingerprint unlock on Android: the app keeps it encrypted by a key in
 * the phone's secure hardware). Version 3: the vault key (DEK); version 2: the key from the password.
 * Throws BadCredentials if the password is wrong.
 */
export async function vaultKeyFor(text, password) {
  const blob = parseBlob(text);
  let raw;
  if (blob.v === 2) raw = await deriveRaw(password, fromB64(blob.salt), blob.kdf);
  else {
    const w = fromB64(blob.wrap);
    try { raw = await ungcm(await deriveKey(password, fromB64(blob.salt), blob.kdf), w.subarray(0, 12), w.subarray(12), AAD_PW); }
    catch { throw new BadCredentials("Invalid credentials."); }
  }
  await Vault.openWithKey(text, raw, async () => {});     // proves the key is right before anyone stores it
  return raw;
}

/** Checks the structure of a vault.json (no password needed). Returns the object or throws VaultError. */
export function parseBlob(text) {
  let blob;
  try { blob = JSON.parse(text); } catch { throw new VaultError("not_vault"); }
  if (!blob || (blob.v !== 2 && blob.v !== 3)) throw new VaultError("wrong_version");
  const k = blob.kdf;
  const ok = k && Number.isInteger(k.t) && Number.isInteger(k.m) && Number.isInteger(k.p)
    && k.t >= 1 && k.t <= 10 && k.m >= 8 && k.m <= 262144 && k.p >= 1 && k.p <= 16;   // rejects absurd parameters (max 256 MiB)
  if (!ok || ["salt", "nonce", "data"].some((f) => typeof blob[f] !== "string")) {
    throw new VaultError("corrupted");
  }
  if (blob.v === 3 && (typeof blob.wrap !== "string" || blob.wrap.length > 200 || !Array.isArray(blob.rec)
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
    return c;
  });
}

export class Vault {
  constructor(fields) { Object.assign(this, { rec: [], legacyRecovery: [], newCodes: null }, fields); }

  get entries() { return this.data.entries; }
  /** How many recovery codes still work. */
  get recoveryLeft() { return this.v === 3 ? this.rec.length : this.data.recovery?.length ?? 0; }

  /** save(text) is called on every save with the encrypted vault.json. Returns the vault; codes go in recoveryCodes. */
  static async create(password, secret, recoveryCodes, save) {
    const dekRaw = randBytes(32);
    const vault = new Vault({ v: 3, dekRaw, key: await importRaw(dekRaw), kdf: { ...KDF }, data: { totp: secret, last_step: 0, entries: [] }, _save: save });
    await vault._wrapPassword(password);
    vault.rec = await Promise.all(recoveryCodes.map((c) => wrapWithCode(dekRaw, c)));
    await vault.save();
    return vault;
  }

  /**
   * Opens with the master password. A version 2 vault becomes version 3 here and gets 8 new recovery codes, which the
   * app must show once: they are in vault.newCodes (the old codes still work for this session only, in legacyRecovery).
   */
  static async open(text, password, save) {
    const blob = parseBlob(text);
    let salt;
    try { salt = fromB64(blob.salt); } catch { throw new VaultError("corrupted"); }
    if (blob.v === 2) {
      const old = await Vault._decrypt(blob, await deriveKey(password, salt, blob.kdf), save, null);
      const codes = newRecoveryCodes();
      const dekRaw = randBytes(32);
      const { recovery, ...data } = old.data;
      const vault = new Vault({ v: 3, dekRaw, key: await importRaw(dekRaw), kdf: { ...KDF }, data, _save: save, legacyRecovery: recovery ?? [] });
      await vault._wrapPassword(password);
      vault.rec = await Promise.all(codes.map((c) => wrapWithCode(dekRaw, c)));
      vault.newCodes = codes;
      await vault.save();
      return vault;
    }
    let dekRaw;
    try {
      const w = fromB64(blob.wrap);
      dekRaw = await ungcm(await deriveKey(password, salt, blob.kdf), w.subarray(0, 12), w.subarray(12), AAD_PW);
    } catch { throw new BadCredentials("Invalid credentials."); }
    return Vault._decrypt(blob, await importRaw(dekRaw), save, dekRaw);
  }

  /** Opens with the 32-byte key itself (fingerprint unlock): no Argon2, so it is instant. */
  static async openWithKey(text, raw, save) {
    const blob = parseBlob(text);
    if (!(raw instanceof Uint8Array) || raw.length !== 32) throw new BadCredentials("Invalid credentials.");
    return Vault._decrypt(blob, await importRaw(raw), save, blob.v === 3 ? raw : null);
  }

  /**
   * "I forgot my password": opens a version 3 vault with a recovery code. Nothing is changed yet: the app then checks
   * the Authenticator code (or a second recovery code) and calls finishRecovery(newPassword).
   */
  static async openWithCode(text, code, save) {
    const blob = parseBlob(text);
    if (blob.v !== 3) throw new VaultError("no_recovery");
    const hit = await unwrapWithCode(blob.rec, code);
    if (!hit) throw new BadCredentials("Invalid credentials.");
    const vault = await Vault._decrypt(blob, await importRaw(hit[0]), save, hit[0]);
    vault.pendingCodes = [normCode(code)];
    return vault;
  }

  /** True if this is a second, different recovery code of the vault (for "I lost the password and the Authenticator"). */
  async checkSecondCode(code) {
    if (!this.pendingCodes || this.pendingCodes.includes(normCode(code))) return false;
    const hit = await unwrapWithCode(this.rec, code);
    if (!hit || !safeEqual(toB64(hit[0]), toB64(this.dekRaw))) return false;
    this.pendingCodes.push(normCode(code));
    return true;
  }

  /** Sets the new password and uses up the recovery code(s) that opened the vault. Returns how many codes are left. */
  async finishRecovery(newPassword) {
    for (const c of this.pendingCodes ?? []) {
      const hit = await unwrapWithCode(this.rec, c);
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
    try { plain = await subtle().decrypt({ name: "AES-GCM", iv: nonce, additionalData: blob.v === 3 ? AAD3 : AAD }, key, ct); }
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
    const f = { v: blob.v, key, kdf: blob.kdf, data, _save: save, dekRaw };
    if (blob.v === 2) f.salt = fromB64(blob.salt);
    else Object.assign(f, { salt: fromB64(blob.salt), wrap: blob.wrap, rec: [...blob.rec] });
    return new Vault(f);
  }

  async _wrapPassword(password) {
    this.salt = randBytes(16);
    this.kdf = { ...KDF };
    const iv = randBytes(12);
    this.wrap = toB64(cat(iv, await gcm(await deriveKey(password, this.salt, this.kdf), iv, this.dekRaw, AAD_PW)));
  }

  async toText() {
    const nonce = randBytes(12);
    const plain = te.encode(JSON.stringify(this.data));
    if (this.v === 2) {                              // opened with an old fingerprint key: stays version 2 until a password login
      const ct = await gcm(this.key, nonce, plain, AAD);
      return JSON.stringify({ v: 2, kdf: this.kdf, salt: toB64(this.salt), nonce: toB64(nonce), data: toB64(ct) });
    }
    const ct = await gcm(this.key, nonce, plain, AAD3);
    return JSON.stringify({ v: 3, kdf: this.kdf, salt: toB64(this.salt), wrap: this.wrap, rec: this.rec, nonce: toB64(nonce), data: toB64(ct) });
  }

  async save() { await this._save(await this.toText()); }

  /** Changes the master password (version 3). The recovery codes and the fingerprint key keep working. */
  async changePassword(newPassword) {
    if (this.v !== 3) throw new VaultError("no_recovery");
    await this._wrapPassword(newPassword);
    await this.save();
  }

  /** Makes 8 new recovery codes; the old ones stop working. Returns the codes, to show once. */
  async renewRecoveryCodes() {
    if (this.v !== 3) throw new VaultError("no_recovery");
    const codes = newRecoveryCodes();
    this.rec = await Promise.all(codes.map((c) => wrapWithCode(this.dekRaw, c)));
    this.legacyRecovery = [];
    await this.save();
    return codes;
  }

  /** Accepts the code (±30 s tolerance) only once. */
  async checkTotp(code) {
    code = code.trim().replace(/\s/g, "");
    if (!/^\d{6}$/.test(code)) return false;
    const now = Math.floor(Date.now() / 1000 / TOTP_STEP);
    for (const step of [now - 1, now, now + 1]) {
      if (step > this.data.last_step && safeEqual(await totpAtStep(this.data.totp, step), code)) {
        this.data.last_step = step;                  // stops the same code being reused
        await this.save();
        return true;
      }
    }
    return false;
  }

  /** Consumes a recovery code ("I lost my Authenticator"): returns how many are left, or null if invalid. */
  async useRecovery(code) {
    if (this.v === 3) {
      const hit = await unwrapWithCode(this.rec, code);
      if (hit && safeEqual(toB64(hit[0]), toB64(this.dekRaw))) {
        this.rec.splice(hit[1], 1);
        await this.save();
        return this.rec.length;
      }
    }
    const list = this.v === 3 ? this.legacyRecovery : this.data.recovery;     // a code of the old version, this session only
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
    if (this.v === 3) { this.rec = await Promise.all(recoveryCodes.map((c) => wrapWithCode(this.dekRaw, c))); this.legacyRecovery = []; }
    else this.data.recovery = await Promise.all(recoveryCodes.map(hashCode));
    await this.save();
  }
}

// ---- site tiles (same colors as the desktop app) ----
export const TILE_COLORS = 6;                 // index into the six tile colors defined in style.css

/** Same site name, same color: a small hash that the Python app computes identically. */
export function tileIndex(site) {
  let h = 5381;
  for (const ch of site.toLowerCase()) h = (Math.imul(h, 33) + ch.codePointAt(0)) >>> 0;
  return h % TILE_COLORS;
}

/** First letter or digit of the site name, in capitals ("?" if there is none). */
export function initial(site) {
  return (site.match(/[\p{L}\p{N}]/u)?.[0] ?? "?").toUpperCase();
}
