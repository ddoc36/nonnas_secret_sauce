/* NSS - Nonna's Secret Sauce: web version (PWA) and Android app. Same vault.json format as the Python desktop app. */
import {
  BadCredentials, MIN_PASSWORD, Vault, VaultError, fromB64, generatePassword, initial, newRecoveryCodes, newSecret,
  parseBlob, passwordWeakness, provisioningUri, tileIndex, toB64, vaultKeyFor, verifyCode,
} from "./vault.js";
import { LANGS, getLang, initLang, setLang, t } from "./i18n.js";
import { normHost, siteMatches, suggestName } from "./match.js";
import { DISHES, dishSvg } from "./dishes.js";
import { sauceRise } from "./sauce.js";
import { ICONS } from "./icons.js";
import * as eggs from "./eggs.js";

const KEY = "dnm_vault_v2";                 // encrypted vault, in the browser's localStorage
const THEME_KEY = "dnm_theme";
const LOCK_KEY = "dnm_autolock";
const SVG_NS = "http://www.w3.org/2000/svg";
const AUTOLOCK = { 1: 60, 5: 300, 10: 600, 15: 900, 30: 1800 };   // key -> seconds of inactivity (30 minutes at most)
const APP_VERSION = "1.0.0";
const CLIP_SECONDS = 30;

let vault = null;                           // unlocked vault (in memory only)
let fails = 0;                              // failed login attempts
let lockedUntil = 0;
let rerender = null;                        // redraws the current screen after a language change
let query = "";                             // search text
let lastActivity = Date.now();

// ------------------------------------------------------------------ helpers
function h(tag, attrs = {}, ...kids) {
  const e = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs)) {
    if (k.startsWith("on")) e.addEventListener(k.slice(2), v);
    else if (k === "class") e.className = v;
    else if (v === true) e.setAttribute(k, "");
    else if (v !== false && v != null) e.setAttribute(k, v);
  }
  e.append(...kids.flat().filter((x) => x != null && x !== false));
  return e;
}
const btn = (text, cls, onclick, attrs = {}) => h("button", { type: "button", class: cls, onclick, ...attrs }, text);
const input = (placeholder, type = "text", extra = {}) =>
  h("input", { type, placeholder, "aria-label": placeholder, autocomplete: "off", autocapitalize: "off", spellcheck: "false", ...extra });
const withEye = (inp) => {                   // password box with a show / hide button
  const eye = h("button", { type: "button", class: "eye", "aria-pressed": "false" }, t("show_pw"));
  eye.addEventListener("click", () => {
    const show = inp.type === "password";
    inp.type = show ? "text" : "password";
    eye.textContent = t(show ? "hide_pw" : "show_pw");
    eye.setAttribute("aria-pressed", String(show));
  });
  return h("div", { class: "pwwrap" }, inp, eye);
};
const mount = (...nodes) => document.getElementById("app").replaceChildren(...nodes);
const pause = (ms = 40) => new Promise((r) => setTimeout(r, ms));    // lets the screen repaint before Argon2 runs
const errText = (e, fallback) => (e instanceof VaultError ? t("err_" + e.message) : fallback);

const load = () => { try { return localStorage.getItem(KEY); } catch { return null; } };
const store = async (text) => localStorage.setItem(KEY, text);

function dialog(build) {                     // modal window; resolves with the value passed to done()
  return new Promise((resolve) => {
    const d = h("dialog");
    let result = null;
    d.addEventListener("close", () => { d.remove(); resolve(result); });
    build(d, (value) => { result = value; d.close(); });
    document.body.append(d);
    d.showModal();
  });
}
const sheet = (...kids) => h("div", { class: "sheet" }, ...kids);
const info = (title, text) => dialog((d, done) =>
  d.append(sheet(h("h2", {}, title), h("p", {}, text), h("div", { class: "row" }, btn(t("ok"), "primary", () => done(true))))));
const confirmBox = (title, text, yes = t("yes")) => dialog((d, done) =>
  d.append(sheet(h("h2", {}, title), h("p", {}, text),
    h("div", { class: "row" }, btn(t("cancel"), "", () => done(false)), btn(yes, "primary", () => done(true))))));

async function persist() {
  if (!vault) return false;
  try { await vault.save(); return true; }
  catch { await info(t("error"), t("save_failed")); return false; }
}

// ------------------------------------------------------------------ toast + clipboard
let toastEl = null, toastTimer = null, wipeTimer = null, copiedAt = 0;

function toastClose() {
  clearTimeout(toastTimer);
  toastEl?.remove();
  toastEl = null;
}

/** Small notice at the bottom. With countdown (seconds) it also shows the clipboard timer. */
function toast(title, countdown = 0) {
  toastClose();
  const sub = countdown ? h("span", { class: "sub" }) : null;
  const bar = countdown ? h("i") : null;
  if (bar) bar.style.animationDuration = `${countdown}s`;          // CSSOM, allowed by the CSP
  toastEl = h("div", { class: "toast", role: "status", onclick: toastClose },
    h("span", { class: "tick", "aria-hidden": "true" }, "✓"),
    h("div", { class: "msg" }, h("b", {}, title), sub),
    bar ? h("div", { class: "bar" }, bar) : null);
  document.body.append(toastEl);
  const end = Date.now() + (countdown ? countdown * 1000 : 2500);
  const tick = () => {
    const left = end - Date.now();
    if (left <= 0) return toastClose();
    if (sub) sub.textContent = t("toast_clip", { s: Math.ceil(left / 1000) });
    toastTimer = setTimeout(tick, 250);
  };
  tick();
}

// Inside the Android app (APK) the page talks to the app through window.DNMNative; in a browser it does not exist.
const native = () => window.DNMNative;

async function writeClip(text) {
  if (native()) { try { native().copy(text); return true; } catch { return false; } }
  return navigator.clipboard?.writeText(text).then(() => true, () => false);
}
function wipeClip() {
  if (native()) { try { native().clear(); } catch { /* nothing to do */ } return; }
  navigator.clipboard?.writeText("").catch(() => {});
}

/** Copies text; if wipe, the clipboard is cleared after 30 s (if the system allows it). */
async function copy(text, titleKey, wipe) {
  if (!(await writeClip(text))) return info(t("error"), t("clip_failed"));
  clearTimeout(wipeTimer);
  copiedAt = wipe ? Date.now() : 0;
  if (wipe) wipeTimer = setTimeout(() => { wipeClip(); copiedAt = 0; }, CLIP_SECONDS * 1000);
  toast(t(titleKey), wipe ? CLIP_SECONDS : 0);
}

window.dnmSaved = (ok) => (ok ? toast(t("toast_saved")) : info(t("error"), t("save_err")));   // called by the Android app

// ------------------------------------------------------------------ theme, language, auto-lock
function applyTheme(mode) {
  if (mode === "light" || mode === "dark") document.documentElement.dataset.theme = mode;
  else delete document.documentElement.dataset.theme;
}
const savedTheme = () => { try { return localStorage.getItem(THEME_KEY) || "dark"; } catch { return "dark"; } };
const savedAutolock = () => { try { const v = localStorage.getItem(LOCK_KEY); return v in AUTOLOCK ? v : "5"; } catch { return "5"; } };

function langSelect(cls = "") {
  const s = h("select", { class: cls, "aria-label": t("lang_aria"), onchange: (e) => changeLanguage(e.target.value) },
    ...Object.entries(LANGS).map(([v, name]) => h("option", { value: v }, name)));
  s.value = getLang();
  return s;
}

function changeLanguage(code) {
  const fields = () => [...document.querySelectorAll("#app input:not([type=checkbox])")];
  const kept = fields().map((i) => i.value);                       // what was typed is not lost
  setLang(code);
  rerender?.();
  fields().forEach((i, k) => { if (kept[k] !== undefined) i.value = kept[k]; });
}

function lock() {
  if (!vault) return;
  document.querySelectorAll("dialog").forEach((d) => d.close());
  vault = null;
  pwMode = false;                            // next time: the fingerprint window again
  toastClose();
  if (copiedAt && Date.now() - copiedAt < CLIP_SECONDS * 1000) wipeClip();
  loginScreen();
}

// Auto-lock: during the last 10 seconds the sauce rises from the bottom of the screen. A touch makes it drain away;
// if it reaches the top, the app locks and the sauce drains to show the unlock screen.
const RISE_MS = 10000;
let rise = null;
function checkIdle() {
  const limit = AUTOLOCK[savedAutolock()] * 1000;
  if (!vault || !limit) return;
  const idle = Date.now() - lastActivity;
  if (reducedMotion() || document.hidden) { if (idle > limit) lock(); return; }     // no animation: lock straight away
  if (idle > limit - RISE_MS && !rise) {
    rise = sauceRise({
      progress: () => {
        if (!vault) return 1;
        const left = limit - (Date.now() - lastActivity);
        return left > RISE_MS + 250 ? -1 : 1 - left / RISE_MS;               // -1: the person touched the screen
      },
      onFull: () => { if (vault) lock(); },
      onGone: () => { rise = null; },
    });
  }
}

// ------------------------------------------------------------------ six boxes for the code
function codeBoxes(onEnter) {
  const n = 6;
  const boxes = Array.from({ length: n }, (_, i) => h("input", {
    type: "text", class: "digit", inputmode: "numeric", pattern: "[0-9]*", maxlength: "1", autocomplete: "off",
    "aria-label": t("digit_aria", { i: i + 1, n }),
  }));
  const fill = (text, start = 0) => {
    const digits = text.replace(/\D/g, "");
    if (digits.length >= n) start = 0;
    [...digits.slice(0, n - start)].forEach((d, k) => { boxes[start + k].value = d; boxes[start + k].classList.add("on"); });
    boxes[Math.min(start + digits.length, n - 1)].focus();
  };
  boxes.forEach((b, i) => {
    b.addEventListener("input", () => {
      const d = b.value.replace(/\D/g, "");
      b.value = d.slice(-1);
      b.classList.toggle("on", !!b.value);
      if (d && i < n - 1) boxes[i + 1].focus();
    });
    b.addEventListener("keydown", (e) => {
      if (e.key === "Enter") onEnter?.();
      else if (e.key === "Backspace" && !b.value && i > 0) { e.preventDefault(); boxes[i - 1].value = ""; boxes[i - 1].focus(); }
      else if (e.key === "ArrowLeft" && i > 0) boxes[i - 1].focus();
      else if (e.key === "ArrowRight" && i < n - 1) boxes[i + 1].focus();
    });
    b.addEventListener("paste", (e) => { e.preventDefault(); fill(e.clipboardData?.getData("text") ?? "", i); });
    b.addEventListener("focus", () => b.select());
  });
  return {
    el: h("div", { class: "codebox", role: "group", "aria-label": t("code_aria") }, ...boxes),
    value: () => boxes.map((b) => b.value).join(""),
  };
}

// ------------------------------------------------------------------ living decorations
const reducedMotion = () => matchMedia("(prefers-reduced-motion: reduce)").matches;

/** Soft warm light and a few basil leaves drifting behind the screen (decoration only, ignored by screen readers). */
function ambient(kind = "") {
  const leaf = '<svg viewBox="0 0 40 24" aria-hidden="true"><path d="M2 12C10 0 30 0 38 12C30 24 10 24 2 12Z"/><path class="vein" d="M4 12H36"/></svg>';
  const box = h("div", { class: `ambient ${kind}`, "aria-hidden": "true" },
    h("i", { class: "blob b1" }), h("i", { class: "blob b2" }), h("i", { class: "blob b3" }));
  for (let k = 0; k < 7; k++) {
    const l = h("span", { class: "leaf" });
    l.innerHTML = leaf;                                   // static, trusted markup
    l.style.setProperty("--x", `${(k * 37 + 8) % 100}%`);
    l.style.setProperty("--d", `${16 + (k % 4) * 5}s`);
    l.style.setProperty("--delay", `${-k * 3.3}s`);
    l.style.setProperty("--s", `${0.55 + (k % 3) * 0.25}`);
    box.append(l);
  }
  return box;
}

/** The big logo: the tomato shield breathes, steam rises from it, a halo glows behind it. */
function logoStage(size = 176) {
  const st = h("div", { class: "logo-stage", "aria-hidden": "true" });
  st.style.setProperty("--size", `${size}px`);
  st.innerHTML = '<svg class="steam" viewBox="0 0 120 70"><path class="w w1" d="M38 66c-10-14 10-20 0-36s8-20 2-28"/>'
    + '<path class="w w2" d="M60 66c-10-14 10-22 0-38s8-18 2-26"/><path class="w w3" d="M82 66c-10-14 10-20 0-36s8-20 2-28"/></svg>';
  st.append(h("img", { class: "app-logo", src: "icons/icon-512.png", alt: "", width: size, height: size }));
  return st;
}
const stage = () => document.querySelector(".logo-stage");
function stageFx(cls, ms) {
  const s = stage();
  if (!s) return Promise.resolve();
  s.classList.remove(cls); void s.offsetWidth; s.classList.add(cls);
  return new Promise((r) => setTimeout(() => { s.classList.remove(cls); r(); }, reducedMotion() ? 0 : ms));
}

/** An original fingerprint drawing: nested loops that run down into ridges of different lengths, with a scanning light. */
function fingerprintSvg() {
  const cx = 32, cy = 25;
  // [radius, left tail, right tail, dash pattern]
  const R = [[2.5, 9, 4, ""], [6.5, 16, 10, ""], [10.5, 22, 17, "30 4"], [14.5, 27, 24, ""], [18.5, 30, 28, "40 5 60"],
    [22.5, 22, 30, ""], [26.5, 10, 16, "26 6"]];
  const ridges = R.map(([r, lt, rt, dash]) =>
    `<path d="M${cx - r} ${cy + lt}V${cy}a${r} ${r} 0 0 1 ${2 * r} 0V${cy + rt}"${dash ? ` stroke-dasharray="${dash}"` : ""}/>`).join("");
  return `<svg class="fp-svg" viewBox="0 0 64 64" aria-hidden="true"><defs><linearGradient id="fpscan" x1="0" y1="0" x2="0" y2="1">`
    + `<stop offset="0" stop-color="#C8EC96" stop-opacity="0"/><stop offset=".5" stop-color="#C8EC96" stop-opacity=".9"/><stop offset="1" stop-color="#C8EC96" stop-opacity="0"/>`
    + `</linearGradient></defs><g class="ridges">${ridges}</g><rect class="scan" x="2" y="0" width="60" height="9" fill="url(#fpscan)"/></svg>`;
}
function greeting() {
  const hr = new Date().getHours();
  return t(hr < 5 ? "greet_night" : hr < 12 ? "greet_morning" : hr < 18 ? "greet_afternoon" : "greet_evening");
}

// ------------------------------------------------------------------ fingerprint (Android app, Android 9+)
let bioWaiting = null;
let pwMode = false;                          // the person chose "Use password" in Android's fingerprint window
window.nssBio = (r) => { const w = bioWaiting; bioWaiting = null; w?.(r || { ok: false, error: "failed" }); };   // called by the app
const bioStatus = () => { try { return native()?.bioStatus?.() ?? "unsupported"; } catch { return "unsupported"; } };
function bioAsk(method, ...args) {
  return new Promise((resolve) => {
    bioWaiting = resolve;
    try { native()[method](...args); } catch { bioWaiting = null; resolve({ ok: false, error: "failed" }); }
  });
}
function bioError(r) {
  if (r.error === "cancel" || r.error === "interrupted") return Promise.resolve();
  const key = { invalidated: "bio_invalidated", lockout: "bio_lockout", none: "bio_none" }[r.error] ?? "bio_failed";
  return info(t("bio_name"), t(key));
}

async function bioLogin() {
  if (bioWaiting) return;
  const ctx = autofillCtx();
  const sub = ctx?.domain ? t("bio_sub_fill", { d: normHost(ctx.domain) }) : t("bio_sub");
  const r = await bioAsk("bioUnlock", t("bio_title"), sub, t("bio_use_pw"));
  if (!r.ok) {
    if (r.error === "interrupted") return;                   // Android closed it (the app went to the background): asked again on return
    if (r.error !== "cancel") await bioError(r);
    pwMode = true;                                           // "Use password", or the sensor cannot be used: show the password login
    return loginScreen();
  }
  let v = null;
  try { v = await Vault.openWithKey(load(), fromB64(r.secret), store); }
  catch (e) {
    try { native().bioDisable(); } catch { /* nothing to do */ }
    await info(t("bio_name"), e instanceof BadCredentials ? t("bio_stale") : errText(e, t("unexpected")));
    pwMode = true;
    return loginScreen();
  }
  fails = 0;
  vault = v;
  lastActivity = Date.now();
  if (!ctx) await stageFx("unlocked", 650);
  afterLogin();
}

async function bioSetup() {
  const st = bioStatus();
  if (st === "on") {
    if (!(await confirmBox(t("bio_name"), t("bio_off_confirm"), t("bio_off_btn")))) return;
    try { native().bioDisable(); } catch { /* nothing to do */ }
    toast(t("bio_off_toast"));
    return;
  }
  if (st === "none") return info(t("bio_name"), t("bio_none"));
  const raw = await dialog((d, done) => {
    const pw = input(t("master_pw"), "password");
    const err = h("p", { class: "err", hidden: true });
    const go = btn(t("bio_on_btn"), "primary big", async () => {
      const wait = lockedUntil - Date.now();
      if (wait > 0) { err.hidden = false; err.textContent = t("wait_msg", { s: Math.ceil(wait / 1000) }); return; }
      go.disabled = true; go.textContent = t("verifying"); await pause();
      try { const key = await vaultKeyFor(load(), pw.value); fails = 0; done(key); }
      catch {
        fails++; lockedUntil = Date.now() + Math.min(2 ** fails, 60) * 1000;
        err.hidden = false; err.textContent = t("invalid_pw"); go.disabled = false; go.textContent = t("bio_on_btn");
      }
    });
    pw.addEventListener("keydown", (e) => { if (e.key === "Enter") go.click(); });
    const art = h("div", { class: "fp-art big" }); art.innerHTML = fingerprintSvg();
    d.append(sheet(art, h("h2", {}, t("bio_name")), h("p", {}, t("bio_enable_text")), withEye(pw), err, go,
      btn(t("cancel"), "link", () => done(null))));
    setTimeout(() => pw.focus(), 50);
  });
  if (!raw) return;
  const r = await bioAsk("bioEnable", toB64(raw), t("bio_title"), t("bio_sub_enable"), t("cancel"));
  raw.fill(0);
  if (r.ok) toast(t("bio_on_toast")); else bioError(r);
}

// ------------------------------------------------------------------ cooking screen (shown while the vault unlocks)
/** The pot. With ladle: the ladle goes into the sauce and its tip travels in a circle (SMIL), the handle follows. */
function potSvg({ ladle = false, width = 250 } = {}) {
  let l = "";
  if (ladle) {
    const N = 32, f = (k) => { const a = (k / N) * 2 * Math.PI;
      return { tx: 176 + 7 * Math.cos(a), ty: -2 + 2.5 * Math.sin(a), ex: 100 + 28 * Math.cos(a), ey: 87 + 5 * Math.sin(a) }; };
    const fr = Array.from({ length: N + 1 }, (_, k) => f(k));
    const vals = (fn) => fr.map(fn).map((v) => v.toFixed(1)).join(";");
    const anim = (attr, fn) => `<animate attributeName="${attr}" dur="1.6s" repeatCount="indefinite" values="${vals(fn)}"/>`;
    const d0 = `M${fr[0].tx.toFixed(1)} ${fr[0].ty.toFixed(1)}L${fr[0].ex.toFixed(1)} ${fr[0].ey.toFixed(1)}`;
    const dv = fr.map((p) => `M${p.tx.toFixed(1)} ${p.ty.toFixed(1)}L${p.ex.toFixed(1)} ${p.ey.toFixed(1)}`).join(";");
    l = `<g class="ladle">
  <path d="${d0}" fill="none" stroke="#B0BEC5" stroke-width="4.5" stroke-linecap="round"><animate attributeName="d" dur="1.6s" repeatCount="indefinite" values="${dv}"/></path>
  <circle r="3.6" cx="${fr[0].tx.toFixed(1)}" cy="${fr[0].ty.toFixed(1)}" fill="none" stroke="#B0BEC5" stroke-width="2.2">${anim("cx", (p) => p.tx)}${anim("cy", (p) => p.ty)}</circle>
  <ellipse rx="6.5" ry="2.2" cx="${fr[0].ex.toFixed(1)}" cy="${fr[0].ey.toFixed(1)}" fill="#B71C1C">${anim("cx", (p) => p.ex)}${anim("cy", (p) => p.ey)}</ellipse>
  <ellipse class="wake" rx="12" ry="4" cx="${fr[0].ex.toFixed(1)}" cy="${fr[0].ey.toFixed(1)}" fill="none" stroke="#fff" stroke-opacity=".4" stroke-width="1.4">${anim("cx", (p) => p.ex)}${anim("cy", (p) => p.ey)}</ellipse>
</g>`;
  }
  return `<svg class="pot" viewBox="0 -24 200 204" width="${width}" role="img" aria-hidden="true" xmlns="http://www.w3.org/2000/svg">
  <path class="steam s1" d="M70 58c-8-10 8-16 0-28"/><path class="steam s2" d="M100 54c-8-10 8-16 0-30"/><path class="steam s3" d="M130 58c-8-10 8-16 0-28"/>
  <path class="handle" d="M26 92h-12a6 6 0 0 0 0 12h12M174 92h12a6 6 0 0 1 0 12h-12"/>
  <path class="body" d="M28 84h144v54a22 22 0 0 1-22 22H50a22 22 0 0 1-22-22z"/>
  <path class="band" d="M28 120h144"/><path class="shine" d="M40 100v34"/>
  <ellipse class="rim" cx="100" cy="84" rx="72" ry="14"/><ellipse class="inner" cx="100" cy="85" rx="66" ry="11"/>
  <ellipse class="sauce" cx="100" cy="86" rx="62" ry="10"/><ellipse class="swirl" cx="100" cy="86" rx="40" ry="6"/>
  <circle class="bub b1" cx="78" cy="85" r="4"/><circle class="bub b2" cx="118" cy="87" r="3"/><circle class="bub b3" cx="98" cy="83" r="2.5"/>
  ${l}
</svg>`;
}
const potNode = (opts) => { const w = h("div", { class: "pot-wrap" }); w.innerHTML = potSvg(opts); return w; };   // static, trusted markup
const TIP_COUNT = 12;
const COOK_MIN_MS = 5000;                    // long enough to read the tip

function showCooking() {                     // overlay: the typed values underneath stay untouched
  const tip = t("tip_" + (1 + Math.floor(Math.random() * TIP_COUNT)));
  const holder = potNode({ ladle: true, width: 250 });
  if (matchMedia("(prefers-reduced-motion: reduce)").matches) holder.querySelectorAll("animate").forEach((a) => a.remove());
  const box = h("div", { class: "cook", role: "status", "aria-live": "polite" },
    holder,
    h("div", { class: "cook-title" }, t("cook_title")),
    h("div", { class: "tip" }, h("b", {}, t("tip_label")), h("span", {}, tip)));
  document.body.append(box);
  return () => box.remove();
}

// ------------------------------------------------------------------ login
/**
 * Fingerprint on: the screen shows only the logo, and Android's own fingerprint window appears on top of it
 * (with its "Use password" button). Nothing about the fingerprint is drawn by the app itself.
 */
function bioGate() {
  rerender = bioGate;
  const ctx = autofillCtx();
  const st = logoStage();
  st.addEventListener("click", bioLogin);                 // a tap on the logo asks again
  mount(ambient(), h("div", { class: "center login gate reveal" }, st,
    h("div", { class: "brand" }, "NSS"), h("div", { class: "subtitle" }, "Nonna's Secret Sauce"),
    ctx?.domain ? h("p", { class: "for-site" }, ctx.app ? `${normHost(ctx.domain)} · ${ctx.app}` : normHost(ctx.domain)) : null));
  setTimeout(() => { if (rerender === bioGate && !document.hidden) bioLogin(); }, ctx ? 120 : rise ? 1300 : 350);   // after the sauce has drained
}
document.addEventListener("visibilitychange", () => {     // back in the app: the fingerprint window comes back too
  if (!document.hidden && rerender === bioGate && !vault) setTimeout(() => { if (!document.hidden && rerender === bioGate) bioLogin(); }, 250);
});

function loginScreen(recovery = false) {
  if (!recovery && !pwMode && bioStatus() === "on") return bioGate();
  rerender = () => loginScreen(recovery);
  const pw = input(t("master_pw"), "password");
  pw.addEventListener("input", () => stage()?.classList.toggle("typing", pw.value.length > 0));
  const boxes = recovery ? null : codeBoxes(() => go.click());
  const code = recovery ? input(t("recovery_ph")) : null;
  const getCode = () => (recovery ? code.value : boxes.value());
  const go = btn(t("login"), "primary big", () => login(recovery, pw, getCode, go));
  for (const el of recovery ? [pw, code] : [pw]) el.addEventListener("keydown", (e) => { if (e.key === "Enter") go.click(); });
  const ctx = autofillCtx();
  mount(ambient(), langSelect("lang"), h("div", { class: "center login reveal" },
    logoStage(),
    h("div", { class: "brand" }, "NSS"),
    h("div", { class: "subtitle" }, "Nonna's Secret Sauce"),
    ctx?.domain ? h("p", { class: "for-site" }, t(ctx.mode === "save" ? "af_save_for" : "af_fill_for", { d: normHost(ctx.domain) })) : null,
    h("p", { class: "muted" }, recovery ? t("login_hint_rec") : t("login_hint")),
    h("div", { class: "stack" }, withEye(pw), recovery ? code : boxes.el, go,
      btn(recovery ? t("use_auth") : t("lost_auth"), "link", () => loginScreen(!recovery)),
      ctx ? null : btn(t("import_link"), "link", importVault))));
}

async function login(recovery, pw, getCode, button) {
  const wait = lockedUntil - Date.now();
  if (wait > 0) return info(t("wait_title"), t("wait_msg", { s: Math.ceil(wait / 1000) }));
  button.disabled = true;
  button.textContent = t("verifying");
  const started = Date.now();
  const hideCooking = showCooking();
  await pause();
  const reset = () => { hideCooking(); button.disabled = false; button.textContent = t("login"); };
  let v = null, ok = false, left = null;
  try {
    try { v = await Vault.open(load(), pw.value, store); }
    catch (e) { if (!(e instanceof BadCredentials)) throw e; }
    if (v && recovery) { left = await v.useRecovery(getCode()); ok = left !== null; }
    else if (v) ok = await v.checkTotp(getCode());
  } catch (e) {
    reset();
    return info(t("error"), errText(e, t("unexpected")));
  }
  if (!ok) {                                 // same message for a wrong password or a wrong code
    fails++;
    lockedUntil = Date.now() + Math.min(2 ** fails, 60) * 1000;
    reset();
    stageFx("shake", 600);
    return info(t("error"), t("invalid_creds"));
  }
  fails = 0;
  vault = v;
  lastActivity = Date.now();
  const minWait = autofillCtx() ? 0 : COOK_MIN_MS;          // filling a website: no time for the tip, go straight on
  await new Promise((r) => setTimeout(r, Math.max(0, minWait - (Date.now() - started))));
  hideCooking();
  if (recovery) await info(t("recovery_title"), t("recovery_used", { n: left }));
  afterLogin();
}

// ------------------------------------------------------------------ first run
function setupScreen() {
  rerender = setupScreen;
  const p1 = input(t("master_pw"), "password", { autocomplete: "new-password" });
  const p2 = input(t("repeat_pw"), "password", { autocomplete: "new-password" });
  const next = async () => {
    if (p1.value.length < MIN_PASSWORD) return info(t("password"), t("pw_short", { n: MIN_PASSWORD }));
    if (passwordWeakness(p1.value)) return info(t("password"), t("pw_weak"));
    if (p1.value !== p2.value) return info(t("password"), t("pw_mismatch"));
    const pwd = p1.value;
    rerender = null;                         // no language menu during the Authenticator setup
    const box = h("div", { class: "center" });
    mount(box);
    enroll(box, async (secret, codes) => {
      try {
        vault = await Vault.create(pwd, secret, codes, store);
        navigator.storage?.persist?.();      // asks the browser not to delete the data
      } catch { return info(t("error"), t("create_failed")); }
      lastActivity = Date.now();
      mainScreen();
    });
  };
  mount(ambient(), langSelect("lang"), h("div", { class: "center login reveal" },
    logoStage(),
    h("div", { class: "brand" }, "NSS"),
    h("div", { class: "subtitle" }, "Nonna's Secret Sauce"),
    h("div", { class: "stack" },
      h("p", { class: "muted" }, t("setup_intro", { n: MIN_PASSWORD })),
      withEye(p1), withEye(p2), btn(t("continue"), "green big", next),
      btn(t("import_setup"), "link", importVault))));
}

function qrSvg(text) {                       // QR code as SVG, always black on white
  const qr = qrcode(0, "M");
  qr.addData(text);
  qr.make();
  const n = qr.getModuleCount(), m = 3;
  let d = "";
  for (let r = 0; r < n; r++) for (let c = 0; c < n; c++) if (qr.isDark(r, c)) d += `M${c + m} ${r + m}h1v1h-1z`;
  const svg = document.createElementNS(SVG_NS, "svg");
  svg.setAttribute("viewBox", `0 0 ${n + 2 * m} ${n + 2 * m}`);
  svg.setAttribute("class", "qr");
  svg.setAttribute("role", "img");
  svg.setAttribute("aria-label", t("qr_aria"));
  svg.setAttribute("shape-rendering", "crispEdges");
  const bg = document.createElementNS(SVG_NS, "rect");
  for (const [k, v] of [["width", n + 2 * m], ["height", n + 2 * m], ["fill", "#fff"]]) bg.setAttribute(k, v);
  const path = document.createElementNS(SVG_NS, "path");
  path.setAttribute("d", d);
  path.setAttribute("fill", "#000");
  svg.append(bg, path);
  return svg;
}

/** Two steps inside 'box': QR code + code confirmation, then recovery codes.
 *  Calls onDone(secret, codes) only when the user is finished. */
function enroll(box, onDone) {
  const secret = newSecret();

  const stepScan = () => {
    const key = h("code", { class: "key", "aria-label": t("key_aria") }, secret.match(/.{4}/g).join(" "));
    const confirm = async () => {
      if (await verifyCode(secret, code.value())) stepCodes();
      else info(t("wrong_code_title"), t("wrong_code_msg"));
    };
    const code = codeBoxes(confirm);
    box.replaceChildren(h("div", { class: "stack" },
      h("div", { class: "title" }, t("link_title")),
      h("p", { class: "muted" }, t("link_text")),
      qrSvg(provisioningUri(secret)),
      h("p", { class: "muted" }, t("manual_key")), key,
      btn(t("copy_key"), "", () => copy(secret, "toast_key", true)),
      native() ? btn(t("open_auth"), "", () => { if (!native().openUri(provisioningUri(secret))) info(t("error"), t("no_auth_app")); }) : null,
      h("p", { class: "muted" }, t("code6_hint")),
      code.el, btn(t("confirm"), "primary big", confirm)));
  };

  const stepCodes = () => {
    const codes = newRecoveryCodes();
    const done = btn(t("done"), "primary big", () => onDone(secret, codes), { disabled: true });
    const saved = h("input", { type: "checkbox", id: "saved", onchange: () => { done.disabled = !saved.checked; } });
    const copyBtn = btn(t("copy"), "", async () => { await copy(codes.join("\n"), "toast_codes", true); copyBtn.textContent = t("copied"); });
    box.replaceChildren(h("div", { class: "stack" },
      h("div", { class: "title" }, t("rc_title")),
      h("p", { class: "muted" }, t("rc_text")),
      h("pre", { class: "codes" }, codes.join("\n")), copyBtn,
      h("label", { class: "check" }, saved, t("saved_check")), done));
  };

  stepScan();
}

// ------------------------------------------------------------------ main screen
function mainScreen(keepQuery = false) {
  if (!vault) return loginScreen();
  rerender = () => mainScreen(true);
  if (!keepQuery) query = "";
  const search = input(t("search_ph"), "search", { class: "search", value: query });
  search.addEventListener("input", () => { query = search.value; refresh(); });

  const gear = h("button", { type: "button", class: "gear", "aria-label": t("settings"), title: t("settings"), onclick: openSettings });
  gear.innerHTML = GEAR_SVG;                                // static, trusted markup

  jarsEnter = true;
  mount(ambient("soft"), h("div", { class: "shell" },
    h("aside", { class: "side" },
      h("div", { class: "logo" }, h("img", { class: "side-logo", src: "icons/icon-512.png", alt: "", width: 64, height: 64 }), h("span", {}, "NSS")),
      h("div", { class: "greet" }, h("b", {}, greeting()), h("span", { id: "pantry" })),
      h("div", { class: "topbtns" }, btn(t("add_account"), "primary big add", () => entryDialog()), btn(t("lock_btn"), "outline big", lock))),
    h("main", { class: "list" },
      h("div", { class: "bar" }, search, h("span", { class: "count", id: "count" }), gear),
      h("p", { class: "hint" }, t("jar_hint")),
      h("div", { id: "cards" }))));
  refresh();
}

function logoNode(e) {
  if (e.logo && /^[A-Za-z0-9+/=]+$/.test(e.logo)) return h("div", { class: "avatar" }, h("img", { src: `data:image/png;base64,${e.logo}`, alt: "" }));
  return h("div", { class: `avatar tile c${tileIndex(e.site)}`, "aria-hidden": "true" }, initial(e.site));   // colored tile with the initial
}

let jarsEnter = false;                       // jars drop onto the shelf only when the screen opens, not while searching
function refresh() {
  const q = query.trim().toLowerCase();
  const pantry = document.getElementById("pantry");
  if (pantry) pantry.textContent = vault.entries.length === 1 ? t("pantry_1") : t("pantry_n", { n: vault.entries.length });
  const shown = vault.entries.map((e, i) => [i, e]).filter(([, e]) => e.site.toLowerCase().includes(q) || e.user.toLowerCase().includes(q) || (e.url ?? "").includes(q));
  const count = document.getElementById("count");
  const text = shown.length === 1 ? t("count_1") : t("count_n", { n: shown.length });
  if (count.textContent !== text) { count.textContent = text; count.classList.remove("pop"); void count.offsetWidth; count.classList.add("pop"); }
  const cards = document.getElementById("cards");
  if (!vault.entries.length) {
    return cards.replaceChildren(h("div", { class: "empty" },
      h("img", { class: "logo-img bob", src: "icons/icon-512.png", alt: "" }),
      h("h2", {}, t("empty_title")), h("p", { class: "muted" }, t("empty_text")),
      btn(t("add_first"), "primary big", () => entryDialog())));
  }
  const extra = eggs.recipeCard(q);
  if (!shown.length) return cards.replaceChildren(...(extra ? [extra] : [h("p", { class: "muted none" }, t("no_results"))]));
  cards.replaceChildren(...(extra ? [extra] : []), h("div", { class: jarsEnter ? "jars enter" : "jars" }, ...shown.map(([i, e], k) => jar(e, i, k))));
  jarsEnter = false;
}

/** The dish that fills a jar, or null for the classic look. */
function dishNode(id, cls = "dish") {
  if (!DISHES.includes(id)) return null;
  const n = h("span", { class: cls, "aria-hidden": "true" });
  n.innerHTML = dishSvg(id);                          // generated by dishes.js from fixed shapes, no user text
  return n;
}

function jar(e, i, k = 0) {                  // one jar on the shelf: tap it to open the actions
  const icon = e.logo && /^[A-Za-z0-9+/=]+$/.test(e.logo);
  const dish = dishNode(e.dish);
  const label = icon
    ? h("div", { class: "label has-icon" }, h("img", { src: `data:image/png;base64,${e.logo}`, alt: "" }))
    : h("div", { class: "label", "aria-hidden": "true" }, initial(e.site));
  const el = h("button", { type: "button", class: "jar", "data-i": String(i), "aria-label": `${e.site}, ${e.user}`, onclick: () => jarSheet(i) },
    h("span", { class: "lid" }), h("span", { class: dish ? "glass has-dish" : "glass" }, dish ?? (icon ? null : h("span", { class: "sauce" }, h("i"))), label, h("span", { class: "gleam" })),
    h("span", { class: "jname" }, e.site));
  el.style.setProperty("--i", String(Math.min(k, 24)));        // stagger of the entrance animation
  el.style.setProperty("--w", `${(k * 0.37) % 1.6}s`);         // each jar sloshes a little out of step
  return el;
}

async function jarSheet(i) {
  const e = vault.entries[i];
  const act = await dialog((d, done) => d.append(sheet(
    h("h2", {}, e.site), h("p", {}, e.user), e.url ? h("p", { class: "muted" }, e.url) : null,
    btn(t("sheet_pw"), "primary big", () => done("pw")),
    btn(t("sheet_user"), "outline big", () => done("user")),
    h("div", { class: "row" }, btn(t("aria_edit"), "", () => done("edit")), btn(t("aria_delete"), "danger", () => done("del"))),
    btn(t("close_btn"), "link", () => done(null)))));
  if (!vault || !act) return;
  if (act === "pw" || act === "user") {
    const j = document.querySelector(`.jar[data-i="${i}"]`);
    if (j) { j.classList.remove("hop"); void j.offsetWidth; j.classList.add("hop"); }
  }
  if (act === "pw") copy(e.pass, "toast_pw", true);
  else if (act === "user") copy(e.user, "toast_user", false);
  else if (act === "edit") entryDialog(i);
  else if (act === "del") removeEntry(i);
}

async function removeEntry(i) {
  if (!(await confirmBox(t("delete_title"), t("delete_msg")))) return;
  if (!vault) return;
  vault.entries.splice(i, 1);
  await persist();
  if (vault) refresh();
}

async function thumbnail(file) {             // PNG up to 100x100, like the desktop app
  const bmp = await createImageBitmap(file);
  const s = Math.min(1, 100 / Math.max(bmp.width, bmp.height));
  const c = document.createElement("canvas");
  c.width = Math.max(1, Math.round(bmp.width * s));
  c.height = Math.max(1, Math.round(bmp.height * s));
  c.getContext("2d").drawImage(bmp, 0, 0, c.width, c.height);
  return c.toDataURL("image/png").split(",")[1];
}

function pickFile(accept, onFile) {
  const f = h("input", { type: "file", accept });
  f.addEventListener("change", () => f.files[0] && onFile(f.files[0]));
  f.click();
}

function entryDialog(editIndex = null, prefill = null) {
  const old = editIndex === null ? (prefill ?? null) : vault.entries[editIndex];
  return dialog((d, done) => {
    const site = input(t("site_name"), "text", { value: old?.site ?? "" });
    const url = input(t("site_web"), "text", { value: old?.url ?? "", inputmode: "url" });
    const user = input(t("user_email"), "text", { value: old?.user ?? "", inputmode: "email" });
    const pass = input(t("password"), "text", { value: old?.pass ?? "" });
    let logo = old?.logo ?? null;
    let dish = DISHES.includes(old?.dish) ? old.dish : "";
    const status = h("p", {}, logo ? t("logo_ok") : t("no_logo"));
    const opts = ["", ...DISHES].map((id) => {
      const o = h("button", { type: "button", class: "dishopt", "aria-pressed": String(id === dish), "data-dish": id || "classic",
        onclick: () => { dish = id; opts.forEach((x) => x.setAttribute("aria-pressed", String(x === o))); } },
      h("span", { class: "mini" }, dishNode(id, "dish") ?? h("span", { class: "sauce" }, h("i"))), h("span", { class: "dname" }, t("dish_" + (id || "classic"))));
      return o;
    });
    const picker = h("div", { class: "dishpick" }, h("span", { class: "dtitle" }, t("dish_title")), h("div", { class: "dishgrid" }, ...opts));
    d.append(sheet(h("h2", {}, t("dlg_title")), site, url, user, pass, picker, status,
      btn(t("load_icon"), "", () => pickFile("image/*", async (file) => {
        try { logo = await thumbnail(file); status.textContent = t("logo_ok"); }
        catch { info(t("error"), t("bad_image")); }
      })),
      btn(t("generate"), "", () => { pass.value = generatePassword(); }),
      h("div", { class: "row" }, btn(t("cancel"), "", () => done(false)),
        btn(t("save"), "primary", async () => {
          if (!site.value.trim()) return info(t("missing_title"), t("missing_msg"));
          // keep any field this screen does not know about, so editing never loses data
          const entry = { ...(editIndex === null ? {} : old), site: site.value.trim(), user: user.value, pass: pass.value, logo, url: normHost(url.value), dish };
          if (!entry.url) delete entry.url;
          if (!entry.dish) delete entry.dish;
          if (editIndex === null) vault.entries.push(entry); else vault.entries[editIndex] = entry;
          if (await persist()) { refresh(); done(true); }
        }))));
  });
}

// ------------------------------------------------------------------ autofill (Android app only)
// Android's autofill service (in the app) knows the website and asks us to unlock; the vault never leaves this page
// except for the single login the user picks here.
const autofillCtx = () => { try { const s = native()?.autofillContext?.(); return s ? JSON.parse(s) : null; } catch { return null; } };

async function afterLogin() {
  const ctx = autofillCtx();
  if (ctx?.mode === "fill" && ctx.domain) return fillScreen(normHost(ctx.domain));
  eggs.unlocked();
  mainScreen();
  const thanks = ctx ? null : eggs.hundredCheck();
  if (thanks) setTimeout(() => { if (vault) info(thanks.title, thanks.text); }, 900);
  await offerPendingSave(ctx?.mode === "save");
}

/** A login the phone saw being typed on a website: one tap stores it (or updates the password of the same login). */
async function offerPendingSave(closeAfter) {
  let p = null;
  try { const s = native()?.pendingSave?.(); p = s ? JSON.parse(s) : null; } catch { p = null; }
  const finish = () => { try { native()?.clearPendingSave?.(); } catch { /* nothing to do */ } if (closeAfter) try { native()?.finishAutofill?.(); } catch { /* nothing to do */ } };
  const domain = normHost(p?.domain);
  if (!p || !domain || !vault) return finish();
  const at = vault.entries.findIndex((e) => siteMatches(e.url, domain) && e.user === p.user);
  if (at >= 0) {
    if (vault.entries[at].pass !== p.pass && await confirmBox(t("save_offer_title"), t("update_offer_text", { u: p.user, d: domain }), t("update_yes"))) {
      vault.entries[at] = { ...vault.entries[at], pass: p.pass };
      if (await persist()) { refresh(); toast(t("toast_updated")); }
    }
    return finish();
  }
  const choice = await dialog((d, done) => d.append(sheet(
    h("h2", {}, t("save_offer_title")), h("p", {}, t("save_offer_text", { d: domain, u: p.user || "-" })),
    btn(t("save_yes"), "primary big", () => done("save")), btn(t("save_edit"), "outline big", () => done("edit")),
    btn(t("cancel"), "link", () => done(null)))));
  const entry = { site: suggestName(domain) || domain, url: domain, user: p.user, pass: p.pass, logo: null };
  if (choice === "save") {
    vault.entries.push(entry);
    if (await persist()) { refresh(); toast(t("toast_saved_login")); }
  } else if (choice === "edit") await entryDialog(null, entry);
  finish();
}

/** Shown instead of the main screen when a website asked for a login: only the accounts of that site are listed. */
function fillScreen(domain) {
  rerender = null;
  let showAll = false;
  const leave = () => { try { native()?.finishAutofill?.(); } catch { /* nothing to do */ } };
  const pick = async (e) => {
    if (!siteMatches(e.url, domain) && !(await confirmBox(t("fill_title"), t("fill_warn", { d: domain }), t("fill_anyway")))) return;
    let ok = false;
    try { ok = !!native()?.autofillPick?.(e.user, e.pass); } catch { ok = false; }
    if (!ok) info(t("error"), t("fill_fail"));
  };
  const matches = vault.entries.filter((e) => siteMatches(e.url, domain));
  if (matches.length === 1) {                // only one login for this site: fill it right away
    mount(ambient(), h("div", { class: "center login" }, logoStage(140), h("h2", {}, t("fill_now", { d: domain })),
      h("p", { class: "muted" }, matches[0].user)));
    let ok = false;
    try { ok = !!native()?.autofillPick?.(matches[0].user, matches[0].pass); } catch { ok = false; }
    if (ok) return;
  }
  const draw = () => {
    const list = vault.entries.filter((e) => showAll || siteMatches(e.url, domain));
    const rows = list.map((e) => h("button", { type: "button", class: "fillrow", onclick: () => pick(e) },
      h("b", {}, e.site), h("span", {}, e.user)));
    mount(ambient(), h("div", { class: "center login reveal" },
      logoStage(130),
      h("h2", {}, t("fill_title")),
      autofillCtx()?.app ? h("p", { class: "for-site" }, t("fill_from", { a: autofillCtx().app })) : null,
      h("p", { class: "muted" }, list.length ? t("fill_for", { d: domain }) : t("fill_none", { d: domain })),
      h("div", { class: "stack" }, ...rows,
        !list.length && !showAll ? btn(t("fill_all"), "", () => { showAll = true; draw(); }) : null,
        btn(t("fill_add"), "", async () => { await entryDialog(null, { site: suggestName(domain), url: domain }); draw(); }),
        btn(t("cancel"), "link", leave))));
  };
  draw();
}

// ------------------------------------------------------------------ settings (a scrolling panel, like Android's Settings)
const GEAR_SVG = '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M19.4 13a7.6 7.6 0 0 0 0-2l2.1-1.6-2-3.5-2.5 1a7.4 7.4 0 0 0-1.7-1L15 3.3h-4l-.4 2.6a7.4 7.4 0 0 0-1.7 1l-2.5-1-2 3.5L6.6 11a7.6 7.6 0 0 0 0 2l-2.2 1.6 2 3.5 2.5-1a7.4 7.4 0 0 0 1.7 1l.4 2.6h4l.4-2.6a7.4 7.4 0 0 0 1.7-1l2.5 1 2-3.5zM13 15.5a3.5 3.5 0 1 1 0-7 3.5 3.5 0 0 1 0 7z" transform="translate(-1 0)"/></svg>';

/** Android-style list of choices (radio buttons). Resolves with the chosen value, or null. */
function choose(title, options, current) {
  return dialog((d, done) => d.append(sheet(h("h2", {}, title),
    h("div", { class: "radios", role: "radiogroup" }, ...options.map(([value, label]) =>
      h("button", { type: "button", class: "radio-row", role: "radio", "aria-checked": String(value === current), onclick: () => done(value) },
        h("span", { class: "radio" }), h("span", {}, label)))),
    btn(t("cancel"), "link", () => done(null)))));
}


function settingRow(icon, title, sub, onclick, trailing = "chev") {
  const tail = trailing === "chev" ? h("span", { class: "st-chev", "aria-hidden": "true" }, "›")
    : h("span", { class: `switch${trailing ? " on" : ""}`, role: "switch", "aria-checked": String(!!trailing) });
  return h("button", { type: "button", class: "st-row", onclick },
    (() => { const s = h("span", { class: "st-ic", "aria-hidden": "true" });
      s.innerHTML = `<svg viewBox="0 0 24 24">${ICONS[icon]}</svg>`; return s; })(),          // static, trusted markup
    h("span", { class: "st-text" }, h("span", { class: "st-title" }, title), sub ? h("span", { class: "st-sub" }, sub) : null), tail);
}

function openSettings() {
  eggs.settingsOpened();
  return dialog((d, done) => {
    d.classList.add("settings");
    const close = () => { d.classList.add("leaving"); setTimeout(() => done(null), reducedMotion() ? 0 : 180); };
    const later = (fn) => async () => { await fn(); if (d.open) draw(); };          // redraw after a change
    const draw = () => {
      const bio = bioStatus(), af = (() => { try { return native()?.autofillStatus?.() ?? "unsupported"; } catch { return "unsupported"; } })();
      const security = [
        ["on", "off", "none"].includes(bio)
          ? settingRow("fingerprint", t("bio_name"), t(bio === "on" ? "st_bio_on" : bio === "none" ? "st_bio_none" : "st_bio_off"), later(bioSetup), bio === "on") : null,
        settingRow("autolock", t("autolock"), t("al_" + savedAutolock()), later(async () => {
          const v = await choose(t("autolock"), Object.keys(AUTOLOCK).map((k) => [k, t("al_" + k)]), savedAutolock());
          if (v) localStorage.setItem(LOCK_KEY, v);
        })),
        settingRow("authenticator", t("st_auth"), t("st_auth_sub"), later(securityReset)),
      ];
      const sections = [
        [t("sec_security"), security],
        af === "on" || af === "off" ? [t("sec_autofill"), [settingRow("autofill", t("st_af"), t(af === "on" ? "st_af_on" : "st_af_off"),
          () => { try { native().openAutofillSettings(); } catch { /* nothing to do */ } })]] : null,
        [t("sec_look"), [
          settingRow("language", t("st_lang"), LANGS[getLang()], later(async () => {
            const v = await choose(t("st_lang"), Object.entries(LANGS), getLang());
            if (v) changeLanguage(v);
          })),
          settingRow("theme", t("st_theme"), t("theme_" + savedTheme()), later(async () => {
            const v = await choose(t("st_theme"), ["system", "light", "dark"].map((k) => [k, t("theme_" + k)]), savedTheme());
            if (v) { localStorage.setItem(THEME_KEY, v); applyTheme(v); }
          })),
        ]],
        [t("sec_data"), [
          settingRow("export", t("st_export"), t("st_export_sub"), exportVault),
          settingRow("import", t("st_import"), t("st_import_sub"), importVault),
        ]],
      ].filter(Boolean);
      const body = h("div", { class: "st-body" },
        ...sections.map(([title, rows]) => h("section", { class: "st-sec" }, h("h3", {}, title), ...rows.filter(Boolean))),
        h("div", { class: "st-foot" }, h("img", { src: "icons/icon-192.png", alt: "", width: 48, height: 48 }),
          h("span", {}, `NSS · Nonna's Secret Sauce · ${APP_VERSION}`)));
      const head = h("header", { class: "st-head" },
        btn("←", "st-back", close, { "aria-label": t("back") }), h("h2", {}, t("settings")));
      const keep = d.querySelector(".st-body")?.scrollTop ?? 0;
      d.replaceChildren(head, body);
      body.scrollTop = keep;
      body.tabIndex = -1;
    };
    draw();
    setTimeout(() => d.querySelector(".st-body")?.focus({ preventScroll: true }), 0);   // no focus ring on the back arrow when it opens
  });
}


// ------------------------------------------------------------------ security, export, import
async function securityReset() {
  if (!(await confirmBox(t("sec_title"), t("sec_confirm"), t("continue_btn")))) return;
  await dialog((d, done) => {
    const box = h("div", { class: "sheet" });
    d.append(box);
    enroll(box, async (secret, codes) => {
      try { await vault.resetMfa(secret, codes); }
      catch { return info(t("error"), t("save_err")); }
      done(true);
      toast(t("new_auth_active"));
    });
  });
}

async function exportVault() {
  const text = load();
  if (!text) return;
  if (native()?.saveFile) { native().saveFile("vault.json", text); return; }   // Android app: "save as" window
  const file = new File([text], "vault.json", { type: "application/json" });
  if (matchMedia("(pointer: coarse)").matches && navigator.canShare?.({ files: [file] })) {
    try { await navigator.share({ files: [file], title: "NSS" }); return; }
    catch (e) { if (e.name === "AbortError") return; }         // otherwise download the file
  }
  const url = URL.createObjectURL(file);
  h("a", { href: url, download: "vault.json" }).click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}

function importVault() {
  pickFile(".json,application/json", async (file) => {
    let text;
    try { text = await file.text(); parseBlob(text); }
    catch (e) { return info(t("error"), errText(e, t("file_read_err"))); }
    if (load() && !(await confirmBox(t("import_title"), t("import_confirm"), t("replace")))) return;
    try {
      const previous = load();
      if (previous) localStorage.setItem(`${KEY}_backup`, previous);   // one last safety copy
      localStorage.setItem(KEY, text);
    } catch { return info(t("error"), t("save_err")); }
    vault = null;
    document.querySelectorAll("dialog").forEach((d) => d.close());
    try { native()?.bioDisable?.(); } catch { /* nothing to do */ }   // the fingerprint was set up for the old vault
    await info(t("done_title"), t("import_ok"));
    loginScreen();
  });
}

// ------------------------------------------------------------------ startup
// NSS never runs inside a frame of another page: that page could hide it and trick taps, or read it if it shares the origin.
if (window.top !== window.self) {
  document.getElementById("app").textContent = "NSS cannot be opened inside another page. / NSS non può essere aperto dentro un'altra pagina.";
  throw new Error("framed");
}
initLang();
eggs.init();
applyTheme(savedTheme());
if (load()) loginScreen(); else setupScreen();
for (const ev of ["pointerdown", "pointermove", "keydown", "touchstart", "scroll", "wheel"]) {
  addEventListener(ev, () => { lastActivity = Date.now(); }, { passive: true, capture: true });
}
setInterval(checkIdle, 250);
document.addEventListener("visibilitychange", () => { if (!document.hidden) checkIdle(); });
if (!native() && "serviceWorker" in navigator && (location.protocol === "https:" || location.hostname === "localhost")) {
  navigator.serviceWorker.register("sw.js").catch(() => {});
}
