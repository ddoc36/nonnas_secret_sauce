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
const AUTOLOCK = { 1: 60, 5: 300, 10: 600, 15: 900, 30: 1800, off: 0 };   // key -> seconds of inactivity (off: never, after a warning)
const APP_VERSION = "2.0.0";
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

async function persist(accounts = false) {
  if (!vault) return false;
  try { await vault.save(); }
  catch { await info(t("error"), t("save_failed")); return false; }
  if (accounts) backupNow();                 // an account was added, changed or deleted
  return true;
}

// ------------------------------------------------------------------ automatic backup (Android app)
// After every change to the accounts, the encrypted vault.json is also written to a file the person chose.
const backupName = () => { try { return native()?.backupStatus?.() ?? ""; } catch { return ""; } };
const canBackup = () => !!native()?.backupChoose;
function backupNow(message = t("backup_toast")) {
  if (!backupName()) return;
  let ok = false;
  try { ok = !!native().backupWrite(load()); } catch { ok = false; }
  if (ok) toast(message); else info(t("backup_title"), t("backup_fail"));
}
let backupWaiting = null;
window.nssBackup = (r) => { const w = backupWaiting; backupWaiting = null; w?.(!!r?.ok); };
/** Opens Android's "save as" window; resolves true when a file was chosen (then writes the vault into it at once). */
function backupChoose() {
  return new Promise((resolve) => {
    backupWaiting = resolve;
    tripOut();
    try { native().backupChoose(); } catch { backupWaiting = null; resolve(false); }
  }).then((ok) => {
    if (ok) backupNow(t("backup_set", { f: backupName() }));          // the first copy is written right away
    return ok;
  });
}
/** The setup step and the Settings row: explains the backup and lets the person choose the file. */
async function backupSetup(firstRun = false) {
  const on = backupName();
  const act = await dialog((d, done) => d.append(sheet(
    h("h2", {}, t("backup_title")), h("p", {}, t("backup_text")),
    on ? h("p", { class: "muted" }, t("st_backup_on", { f: on })) : null,
    btn(on ? t("backup_change") : t("backup_choose"), "primary big", () => done("choose")),
    on ? btn(t("backup_off"), "outline big", () => done("off")) : null,
    btn(firstRun ? t("backup_later") : t("cancel"), "link", () => done(null)))));
  if (act === "choose") await backupChoose();
  else if (act === "off") { try { native().backupClear(); } catch { /* nothing to do */ } toast(t("backup_off_toast")); }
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
const THEMES = ["nero", "persiane", "pomodoro", "basilico", "limone", "amalfi", "melanzana", "tiramisu", "lavagna", "terracotta", "fragola"];      // colors in style.css
function applyTheme(name) {
  const root = document.documentElement;
  root.dataset.theme = name;
  document.querySelector('meta[name="theme-color"]').content = getComputedStyle(root).getPropertyValue("--bg").trim();
}
// NSS 2.0 had "system", "light" and "dark": light becomes the closest light theme, the others black.
const themeName = (v) => (THEMES.includes(v) ? v : v === "light" ? "pomodoro" : "nero");
const savedTheme = () => { try { return themeName(localStorage.getItem(THEME_KEY)); } catch { return "nero"; } };
// Lock when the person leaves the app (another app, the home screen, the screen turns off). Off by default.
const LEAVE_KEY = "nss_leave_lock";
const LEAVE = ["never", "now", "30"];
const savedLeave = () => { try { const v = localStorage.getItem(LEAVE_KEY); return LEAVE.includes(v) ? v : "never"; } catch { return "never"; } };
let awayAt = 0, awayTimer = 0, ownTrip = 0;                 // ownTrip: NSS itself opened another window (file picker, settings)
const tripOut = () => { ownTrip = Date.now(); };
function away(gone) {
  if (gone) {
    if (awayAt) return;
    awayAt = Date.now();
    const mode = savedLeave();
    if (!vault || mode === "never" || Date.now() - ownTrip < 4000) return;
    if (mode === "now") lock();
    else { clearTimeout(awayTimer); awayTimer = setTimeout(() => { if (awayAt) lock(); }, 30000); }
    return;
  }
  const was = awayAt;
  awayAt = 0;
  clearTimeout(awayTimer);
  if (!was || !vault || was - ownTrip < 4000) return;          // back from a window NSS opened itself
  const mode = savedLeave();
  if (mode === "now" || (mode === "30" && Date.now() - was >= 30000)) lock();      // timers may sleep in the background
}
window.nssAway = (gone) => away(!!gone);                   // called by the Android app (onStop / onStart)
document.addEventListener("visibilitychange", () => away(document.hidden));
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
const quickStatus = () => { try { return native()?.bioQuickStatus?.() ?? "unsupported"; } catch { return "unsupported"; } };
/** "strong" (fingerprint or secure face), "quick" (any face or fingerprint Android accepts) or "" (password only). */
const bioMode = () => {
  try { const n = native(); if (!n) return ""; return n.bioMode ? n.bioMode() : n.bioStatus?.() === "on" ? "strong" : ""; } catch { return ""; }
};
function bioAsk(method, ...args) {
  return new Promise((resolve) => {
    bioWaiting = resolve;
    try { native()[method](...args); } catch { bioWaiting = null; resolve({ ok: false, error: "failed" }); }
  });
}
function bioError(r, quick = bioMode() === "quick") {
  if (r.error === "cancel" || r.error === "interrupted") return Promise.resolve();
  const key = { invalidated: quick ? "quick_invalidated" : "bio_invalidated", lockout: "bio_lockout", none: quick ? "quick_none" : "bio_none" }[r.error] ?? "bio_failed";
  return info(t("bio_name"), t(key));
}

async function bioLogin() {
  if (bioWaiting) return;
  const ctx = autofillCtx();
  const sub = ctx?.domain ? t("bio_sub_fill", { d: normHost(ctx.domain) }) : t(bioMode() === "quick" ? "quick_sub" : "bio_sub");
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
  await afterLogin();
  if (!ctx) await offerUpgrade();
}

async function bioSetup(kind = "strong") {
  const quick = kind === "quick";
  const name = t(quick ? "quick_name" : "bio_name");
  const st = quick ? quickStatus() : bioStatus();
  if (st === "on") {
    if (!(await confirmBox(name, t(quick ? "quick_off_confirm" : "bio_off_confirm"), t("bio_off_btn")))) return;
    try { native().bioDisable(); } catch { /* nothing to do */ }
    toast(t(quick ? "quick_off_toast" : "bio_off_toast"));
    return;
  }
  if (st === "none") return info(name, t(quick ? "quick_none" : quickStatus() === "off" ? "bio_none_try_quick" : "bio_none"));
  if (quick && !(await confirmBox(name, t("quick_warning"), t("continue_btn")))) return;
  const other = bioMode();                                  // only one kind at a time: turning one on turns the other off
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
    d.append(sheet(art, h("h2", {}, name), h("p", {}, t(quick ? "quick_enable_text" : "bio_enable_text")),
      other && other !== kind ? h("p", { class: "muted" }, t(quick ? "quick_replaces" : "bio_replaces")) : null, withEye(pw), err, go,
      btn(t("cancel"), "link", () => done(null))));
    setTimeout(() => pw.focus(), 50);
  });
  if (!raw) return;
  const r = await bioAsk(quick ? "bioEnableQuick" : "bioEnable", toB64(raw), t("bio_title"), t(quick ? "quick_sub_enable" : "bio_sub_enable"), t("cancel"));
  raw.fill(0);
  if (r.ok) toast(t(quick ? "quick_on_toast" : "bio_on_toast")); else bioError(r, quick);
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
  ([...document.querySelectorAll("dialog[open]")].pop() ?? document.body).append(box);      // above the Help window too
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
  mount(h("div", { class: "center login gate reveal" }, st,
    h("div", { class: "brand" }, "NSS"), h("div", { class: "subtitle" }, "Nonna's Secret Sauce"),
    ctx?.domain ? h("p", { class: "for-site" }, ctx.app ? `${normHost(ctx.domain)} · ${ctx.app}` : normHost(ctx.domain)) : null));
  setTimeout(() => { if (rerender === bioGate && !document.hidden) bioLogin(); }, ctx ? 120 : rise ? 1300 : 350);   // after the sauce has drained
}
document.addEventListener("visibilitychange", () => {     // back in the app: the fingerprint window comes back too
  if (!document.hidden && rerender === bioGate && !vault) setTimeout(() => { if (!document.hidden && rerender === bioGate) bioLogin(); }, 250);
});

function loginScreen() {
  if (!pwMode && bioMode()) return bioGate();
  rerender = loginScreen;
  const pw = input(t("master_pw"), "password");
  pw.addEventListener("input", () => stage()?.classList.toggle("typing", pw.value.length > 0));
  const boxes = codeBoxes(() => go.click());
  const go = btn(t("login"), "primary big", () => login(false, pw, boxes.value, go));
  pw.addEventListener("keydown", (e) => { if (e.key === "Enter") go.click(); });
  const ctx = autofillCtx();
  mount(helpButton(() => helpWindow()), langSelect("lang"), h("div", { class: "center login reveal" },
    logoStage(),
    h("div", { class: "brand" }, "NSS"),
    h("div", { class: "subtitle" }, "Nonna's Secret Sauce"),
    ctx?.domain ? h("p", { class: "for-site" }, t(ctx.mode === "save" ? "af_save_for" : "af_fill_for", { d: normHost(ctx.domain) })) : null,
    h("p", { class: "muted" }, t("login_hint")),
    h("div", { class: "stack" }, withEye(pw), boxes.el, go)));
}

// ------------------------------------------------------------------ Help: lost Authenticator, lost password, restore from a backup
const iconSpan = (icon) => {                  // static, trusted markup
  const s = h("span", { class: "st-ic", "aria-hidden": "true" });
  s.innerHTML = `<svg viewBox="0 0 24 24">${ICONS[icon]}</svg>`;
  return s;
};
const helpButton = (onclick) => h("button", { type: "button", class: "help", onclick }, iconSpan("help"), t("help"));
const closeDialogs = () => document.querySelectorAll("dialog").forEach((d) => d.close());

// Where a login reads and writes: the vault of this phone, or a backup being restored. The backup is a copy in memory: only when
// someone has really logged in to it does it take the place of the vault (putInPlace).
const phoneVault = () => ({ text: load(), save: store });
function backupVault(text, name) {
  const src = { text, name, save: async (x) => { src.text = x; } };
  return src;
}

const ASIDE = `${KEY}_before_`;               // + date: the vaults replaced by a restore (the last 3)
/** The backup becomes the vault. Returns what to tell the person; throws if there is no room to write. */
function putInPlace(v, src) {
  const previous = load();
  if (previous) {
    localStorage.setItem(ASIDE + Date.now(), previous);
    Object.keys(localStorage).filter((k) => k.startsWith(ASIDE)).sort().slice(0, -3).forEach((k) => localStorage.removeItem(k));
  }
  localStorage.setItem(KEY, src.text);
  v._save = store;
  try { native()?.bioDisable?.(); } catch { /* nothing to do */ }     // the fingerprint was set up for the old vault
  if (!backupName()) return t("restore_done");
  try { native().backupClear(); } catch { /* nothing to do */ }       // that file can be newer than the restored one: never write over it
  return t("restore_done") + "\n\n" + t("restore_backup_off");
}

/** The window behind the Help button. first: "menu" or "restore" (first start, Settings). */
function helpWindow(first = "menu") {
  return dialog((d, done) => {
    const box = h("div", { class: "sheet" });
    d.append(box);
    let src = null;                            // the backup being restored
    const page = (title, ...kids) => box.replaceChildren(h("h2", {}, title), ...kids.filter(Boolean));
    const fileLine = () => (src ? h("p", {}, h("b", {}, t("restore_file", { f: src.name }))) : null);
    const back = () => btn(t("back"), "link", () => (src ? restore() : menu()));
    const onEnter = (go, ...els) => els.forEach((el) => el.addEventListener("keydown", (e) => { if (e.key === "Enter") go.click(); }));
    const code = (label) => input(t(label), "text", { autocapitalize: "characters" });

    function menu() {
      src = null;
      const opt = (icon, title, need, go) => h("button", { type: "button", class: "opt" + (icon === "backup" ? " hot" : ""), onclick: go }, iconSpan(icon),
        h("span", { class: "st-text" }, h("span", { class: "st-title" }, t(title)), h("span", { class: "st-sub" }, t("need", { x: t(need) }))));
      page(t("help_title"), opt("password", "forgot_pw", "forgot_need", forgot), opt("authenticator", "lost_auth", "auth_need", lostAuth),
        autofillCtx() ? null : opt("backup", "restore_title", "restore_need", restore), btn(t("close"), "link", () => done(null)));
    }

    function lostAuth() {
      const pw = input(t("master_pw"), "password"), c = code("recovery_ph");
      const go = btn(t("continue"), "primary big", () => login(true, pw, () => c.value, go, src ?? phoneVault()));
      onEnter(go, pw, c);
      page(t("lost_auth"), fileLine(), h("p", {}, t("auth_text")), h("div", { class: "stack" }, withEye(pw), c, go), back());
    }

    function forgot() {
      const from = src ?? phoneVault();
      let both = false;
      const c1 = code("recovery_ph"), c2 = code("recovery_ph2");
      const boxes = codeBoxes(() => go.click());
      const text = h("p", {}, t("forgot_text"));
      const second = h("div", { class: "stack" }, boxes.el);
      const toggle = h("input", { type: "checkbox", onchange: () => {
        both = toggle.checked;
        text.textContent = t(both ? "forgot_text_both" : "forgot_text");
        second.replaceChildren(both ? c2 : boxes.el);
      } });
      const go = btn(t("continue"), "primary big", async () => {
        const wait = lockedUntil - Date.now();
        if (wait > 0) return info(t("wait_title"), t("wait_msg", { s: Math.ceil(wait / 1000) }));
        let v = null, ok = false;
        try {
          try { v = await Vault.openWithCode(from.text, c1.value, from.save); } catch (e) { if (!(e instanceof BadCredentials)) throw e; }
          if (v) ok = both ? await v.checkSecondCode(c2.value) : await v.checkTotp(boxes.value());
        } catch (e) { return info(t("error"), errText(e, t("unexpected"))); }
        if (!ok) {                               // same message whichever part is wrong
          fails++;
          lockedUntil = Date.now() + Math.min(2 ** fails, 60) * 1000;
          return info(t("error"), t("invalid_creds"));
        }
        fails = 0;
        closeDialogs();
        newPasswordScreen(v, both, from);
      });
      onEnter(go, c1, c2);
      page(t("forgot_title"), fileLine(), text, h("div", { class: "stack" }, c1, second, h("label", { class: "check" }, toggle, t("forgot_both")), go), back());
    }

    function restore() {
      const pick = btn(src ? t("restore_file", { f: src.name }) : t("restore_pick"), "outline big", () => pickFile(".json,application/json", async (file) => {
        try { const text = await file.text(); parseBlob(text); src = backupVault(text, file.name); }
        catch (e) { return info(t("error"), errText(e, t("file_read_err"))); }
        restore();
      }));
      const form = [];
      if (src) {
        const pw = input(t("restore_pw"), "password"), boxes = codeBoxes(() => go.click());
        const go = btn(t("restore_go"), "primary big", () => login(false, pw, boxes.value, go, src));
        onEnter(go, pw);
        form.push(withEye(pw), boxes.el, go, btn(t("restore_forgot"), "link", forgot), btn(t("restore_lost"), "link", lostAuth));
      }
      page(t("restore_title"), h("p", {}, t("restore_text")), h("p", {}, h("b", {}, t("need", { x: t("restore_need") }))), h("div", { class: "stack" }, pick, ...form),
        first === "menu" ? btn(t("back"), "link", menu) : btn(t("close"), "link", () => done(null)));
    }
    ({ menu, restore })[first]();
  });
}

async function login(recovery, pw, getCode, button, src = phoneVault()) {
  const wait = lockedUntil - Date.now();
  if (wait > 0) return info(t("wait_title"), t("wait_msg", { s: Math.ceil(wait / 1000) }));
  const label = button.textContent;
  button.disabled = true;
  button.textContent = t("verifying");
  const started = Date.now();
  const hideCooking = showCooking();
  await pause();
  const reset = () => { hideCooking(); button.disabled = false; button.textContent = label; };
  let v = null, ok = false, left = null;
  try {
    try { v = await Vault.open(src.text, pw.value, src.save); }
    catch (e) { if (!(e instanceof BadCredentials)) throw e; }
    if (v && recovery) { left = await v.useRecovery(getCode()); ok = left !== null; }
    else if (v) ok = await v.checkTotp(getCode());
    if (ok && v.v < 4) await v.upgrade(pw.value);          // a vault of NSS 1.0 or 1.1: only now, after both checks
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
  let restored = null;
  if (src.name) {
    try { restored = putInPlace(v, src); }
    catch { reset(); closeDialogs(); return info(t("error"), t("save_err")); }
  }
  vault = v;
  lastActivity = Date.now();
  const minWait = autofillCtx() ? 0 : COOK_MIN_MS;          // filling a website: no time for the tip, go straight on
  await new Promise((r) => setTimeout(r, Math.max(0, minWait - (Date.now() - started))));
  hideCooking();
  closeDialogs();
  if (restored) await info(t("restore_title"), restored);
  if (recovery) await info(t("recovery_title"), t("recovery_used", { n: left }));
  if (v.newCodes) await migrated(v);
  afterLogin();
}

/** A vault of NSS 1.0 or 1.1 was just turned into the 1.2 format: show its new recovery codes once. */
async function migrated(v) {
  const codes = v.newCodes;
  v.newCodes = null;
  let bio = false;
  if (bioMode()) { try { native().bioDisable(); bio = true; } catch { /* nothing to do */ } }   // the stored key was the old one
  backupNow();                                             // the backup file must not keep the old recovery codes
  await showCodes(codes, t("codes_new_title"), t("migr_text") + (bio ? "\n\n" + t("migr_bio") : ""));
}

/** Shows recovery codes once, with a copy button and an "I've saved them" check. */
function showCodes(codes, title, text) {
  return dialog((d, done) => {
    const ok = btn(t("done"), "primary big", () => done(true), { disabled: true });
    const saved = h("input", { type: "checkbox", onchange: () => { ok.disabled = !saved.checked; } });
    const copyBtn = btn(t("copy"), "", async () => { await copy(codes.join("\n"), "toast_codes", true); copyBtn.textContent = t("copied"); });
    d.addEventListener("cancel", (e) => e.preventDefault());           // Esc / Back cannot skip them
    d.append(sheet(h("h2", {}, title), h("p", {}, text), h("pre", { class: "codes" }, codes.join("\n")), copyBtn,
      h("label", { class: "check" }, saved, t("saved_check")), ok));
  });
}

function newPasswordScreen(v, two, src) {
  rerender = null;
  const p1 = input(t("master_pw"), "password", { autocomplete: "new-password" });
  const p2 = input(t("repeat_pw"), "password", { autocomplete: "new-password" });
  const go = btn(t("save"), "primary big", async () => {
    if (p1.value.length < MIN_PASSWORD) return info(t("password"), t("pw_short", { n: MIN_PASSWORD }));
    if (passwordWeakness(p1.value)) return info(t("password"), t("pw_weak"));
    if (p1.value !== p2.value) return info(t("password"), t("pw_mismatch"));
    go.disabled = true;
    const hideCooking = showCooking();
    await pause();
    let left, restored = null;
    try {
      left = await v.finishRecovery(p1.value);
      if (src.name) restored = putInPlace(v, src);
    }
    catch { hideCooking(); go.disabled = false; return info(t("error"), t("save_err")); }
    hideCooking();
    vault = v;
    lastActivity = Date.now();
    if (restored) await info(t("restore_title"), restored);
    if (v.newCodes) await migrated(v);                     // a vault of NSS 1.1: every old code was replaced
    else await info(t("newpw_title"), t(two ? "newpw_done2" : "newpw_done", { n: left }));
    afterLogin();
  });
  mount(h("div", { class: "center login reveal" },
    logoStage(130), h("div", { class: "title" }, t("newpw_title")),
    h("p", { class: "muted" }, t("newpw_text", { n: MIN_PASSWORD })),
    h("div", { class: "stack" }, withEye(p1), withEye(p2), go)));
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
      if (canBackup()) await backupSetup(true);
    });
  };
  mount(helpButton(() => helpWindow("restore")), langSelect("lang"), h("div", { class: "center login reveal" },
    logoStage(),
    h("div", { class: "brand" }, "NSS"),
    h("div", { class: "subtitle" }, "Nonna's Secret Sauce"),
    h("div", { class: "stack" },
      h("p", { class: "muted" }, t("setup_intro", { n: MIN_PASSWORD })),
      withEye(p1), withEye(p2), btn(t("continue"), "green big", next),
      btn(t("import_setup"), "link", () => helpWindow("restore")))));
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
      native() ? btn(t("open_auth"), "", () => { tripOut(); if (!native().openUri(provisioningUri(secret))) info(t("error"), t("no_auth_app")); }) : null,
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
  mount(h("div", { class: "shell" },
    h("aside", { class: "side" },
      h("div", { class: "greet" }, h("img", { src: "icons/icon-512.png", alt: "NSS", width: 56, height: 56 }), h("b", {}, greeting()), h("span", { id: "pantry" })),
      h("div", { class: "topbtns" }, btn(t("add_account"), "primary big add", () => entryDialog()))),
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
  const extra = eggs.recipeCard(q);
  if (!vault.entries.length && !extra) {
    return cards.replaceChildren(h("div", { class: "empty" },
      h("img", { class: "logo-img bob", src: "icons/icon-512.png", alt: "" }),
      h("h2", {}, t("empty_title")), h("p", { class: "muted" }, t("empty_text")),
      btn(t("add_first"), "primary big", () => entryDialog())));
  }
  if (!shown.length) return cards.replaceChildren(...(extra ? [extra] : [h("p", { class: "muted none" }, t("no_results"))]));
  cards.replaceChildren(...(extra ? [extra] : []), h("div", { class: jarsEnter ? "jars enter" : "jars" }, ...shown.map(([i, e], k) => jar(e, i, k))));
  jarsEnter = false;
}

/** The dish that fills a jar (an account without one shows the tomato pasta). */
function dishNode(id, cls = "dish") {
  if (!DISHES.includes(id)) return null;
  const n = h("span", { class: cls, "aria-hidden": "true" });
  n.innerHTML = dishSvg(id);                          // generated by dishes.js from fixed shapes, no user text
  return n;
}

function jar(e, i, k = 0) {                  // one jar on the shelf: tap it to open the actions
  const icon = e.logo && /^[A-Za-z0-9+/=]+$/.test(e.logo);
  const dish = dishNode(DISHES.includes(e.dish) ? e.dish : "sugo");
  const label = icon
    ? h("div", { class: "label has-icon" }, h("img", { src: `data:image/png;base64,${e.logo}`, alt: "" }))
    : h("div", { class: "label", "aria-hidden": "true" }, initial(e.site));
  const el = h("button", { type: "button", class: "jar", "data-i": String(i), "aria-label": `${e.site}, ${e.user}`, onclick: () => jarSheet(i) },
    h("span", { class: "lid" }), h("span", { class: dish ? "glass has-dish" : "glass" }, dish ?? (icon ? null : h("span", { class: "sauce" }, h("i"))), label),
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
  await persist(true);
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
  tripOut();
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
    let dish = DISHES.includes(old?.dish) ? old.dish : "sugo";
    const status = h("p", {}, logo ? t("logo_ok") : t("no_logo"));
    const opts = DISHES.map((id) => {
      const o = h("button", { type: "button", class: "dishopt", "aria-pressed": String(id === dish), "data-dish": id,
        onclick: () => { dish = id; opts.forEach((x) => x.setAttribute("aria-pressed", String(x === o))); } },
      h("span", { class: "mini" }, dishNode(id, "dish")), h("span", { class: "dname" }, t("dish_" + id)));
      return o;
    });
    const picker = h("div", { class: "dishpick" }, h("span", { class: "dtitle" }, t("dish_title")), h("div", { class: "dishgrid" }, ...opts));
    d.append(sheet(h("h2", {}, t(editIndex === null ? "dlg_title" : "dlg_edit")), site, url, user, pass,
      btn(t("generate"), "link red", () => { pass.value = generatePassword(); }), picker, status,
      btn(t("load_icon"), "", () => pickFile("image/*", async (file) => {
        try { logo = await thumbnail(file); status.textContent = t("logo_ok"); }
        catch { info(t("error"), t("bad_image")); }
      })),
      h("div", { class: "row" }, btn(t("cancel"), "", () => done(false)),
        btn(t("save"), "primary", async () => {
          if (!site.value.trim()) return info(t("missing_title"), t("missing_msg"));
          // keep any field this screen does not know about, so editing never loses data
          const entry = { ...(editIndex === null ? {} : old), site: site.value.trim(), user: user.value, pass: pass.value, logo, url: normHost(url.value), dish };
          if (!entry.url) delete entry.url;
          if (editIndex === null) vault.entries.push(entry); else vault.entries[editIndex] = entry;
          if (await persist(true)) { refresh(); done(true); }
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
  mainScreen();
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
      if (await persist(true)) { refresh(); toast(t("toast_updated")); }
    }
    return finish();
  }
  const choice = closeAfter ? "save" : await dialog((d, done) => d.append(sheet(        // closeAfter: "Save" was just pressed in Android's own window
    h("h2", {}, t("save_offer_title")), h("p", {}, t("save_offer_text", { d: domain, u: p.user || "-" })),
    btn(t("save_yes"), "primary big", () => done("save")), btn(t("save_edit"), "outline big", () => done("edit")),
    btn(t("dont_save"), "link", () => done(null)))));
  const entry = { site: suggestName(domain) || domain, url: domain, user: p.user, pass: p.pass, logo: null };
  if (choice === "save") {
    vault.entries.push(entry);
    if (await persist(true)) { refresh(); toast(t("toast_saved_login")); }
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
    mount(h("div", { class: "center login" }, logoStage(140), h("h2", {}, t("fill_now", { d: domain })),
      h("p", { class: "muted" }, matches[0].user)));
    let ok = false;
    try { ok = !!native()?.autofillPick?.(matches[0].user, matches[0].pass); } catch { ok = false; }
    if (ok) return;
  }
  const draw = () => {
    const list = vault.entries.filter((e) => showAll || siteMatches(e.url, domain));
    const rows = list.map((e) => h("button", { type: "button", class: "fillrow", onclick: () => pick(e) },
      h("b", {}, e.site), h("span", {}, e.user)));
    mount(h("div", { class: "center login reveal" },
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
function choose(title, options, current, swatches = false) {
  return dialog((d, done) => d.append(sheet(h("h2", {}, title),
    h("div", { class: "radios", role: "radiogroup" }, ...options.map(([value, label]) =>
      h("button", { type: "button", class: "radio-row", role: "radio", "aria-checked": String(value === current), onclick: () => done(value) },
        h("span", { class: "radio" }), h("span", {}, label),
        swatches ? h("span", { class: "swatch", "data-theme": value, "aria-hidden": "true" }, h("i"), h("i"), h("i")) : null))),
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
  return dialog((d, done) => {
    d.classList.add("settings");
    const close = () => { d.classList.add("leaving"); setTimeout(() => done(null), reducedMotion() ? 0 : 180); };
    const later = (fn) => async () => { await fn(); if (d.open) draw(); };          // redraw after a change
    const draw = () => {
      const bio = bioStatus(), quick = quickStatus(), af = (() => { try { return native()?.autofillStatus?.() ?? "unsupported"; } catch { return "unsupported"; } })();
      const security = [
        settingRow("lock", t("lock_now"), t("lock_now_sub"), () => { d.close(); lock(); }),
        ["on", "off", "none"].includes(bio)
          ? settingRow("fingerprint", t("bio_name"), t(bio === "on" ? "st_bio_on" : bio === "none" ? "st_bio_none" : "st_bio_off"), later(() => bioSetup("strong")), bio === "on") : null,
        ["on", "off", "none"].includes(quick)
          ? settingRow("face", t("quick_name"), t(quick === "on" ? "st_quick_on" : quick === "none" ? "st_quick_none" : "st_quick_off"), later(() => bioSetup("quick")), quick === "on") : null,
        settingRow("autolock", t("autolock"), t("al_" + savedAutolock()), later(async () => {
          const v = await choose(t("autolock"), Object.keys(AUTOLOCK).map((k) => [k, t("al_" + k)]), savedAutolock());
          if (v === "off" && savedAutolock() !== "off" && !(await confirmBox(t("al_off_title"), t("al_off_text"), t("al_off_btn")))) return;
          if (v) localStorage.setItem(LOCK_KEY, v);
        })),
        settingRow("leave", t("leave_name"), t("leave_" + savedLeave()), later(async () => {
          const v = await choose(t("leave_name"), LEAVE.map((k) => [k, t("leave_" + k)]), savedLeave());
          if (v) { try { localStorage.setItem(LEAVE_KEY, v); } catch { /* nothing to do */ } }
        })),
        settingRow("password", t("st_pw"), t("st_pw_sub"), later(changePassword)),
        settingRow("codes", t("st_codes"), t("st_codes_sub", { n: vault?.recoveryLeft ?? 0 }), later(renewCodes)),
        settingRow("authenticator", t("st_auth"), t("st_auth_sub"), later(securityReset)),
      ];
      const sections = [
        [t("sec_security"), security],
        af === "on" || af === "off" ? [t("sec_autofill"), [settingRow("autofill", t("st_af"), t(af === "on" ? "st_af_on" : "st_af_off"),
          () => { tripOut(); try { native().openAutofillSettings(); } catch { /* nothing to do */ } })]] : null,
        [t("sec_look"), [
          settingRow("language", t("st_lang"), LANGS[getLang()], later(async () => {
            const v = await choose(t("st_lang"), Object.entries(LANGS), getLang());
            if (v) changeLanguage(v);
          })),
          settingRow("theme", t("st_theme"), t("theme_" + savedTheme()), later(async () => {
            const v = await choose(t("st_theme"), THEMES.map((k) => [k, t("theme_" + k)]), savedTheme(), true);
            if (v) { localStorage.setItem(THEME_KEY, v); applyTheme(v); }
          })),
        ]],
        [t("sec_data"), [
          canBackup() ? settingRow("backup", t("st_backup"), backupName() ? t("st_backup_on", { f: backupName() }) : t("st_backup_off"), later(() => backupSetup())) : null,
          settingRow("export", t("st_export"), t("st_export_sub"), exportVault),
          settingRow("import", t("st_import"), t("st_import_sub"), () => helpWindow("restore")),
        ]],
        [t("sec_reset"), [
          settingRow("reset", t("st_reset_set"), t("st_reset_set_sub"), later(resetSettings)),
          settingRow("wipe", t("st_wipe"), t("st_wipe_sub"), wipeAll),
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
/** A small window that asks for the Master Password; resolves true once it is right (checked against the vault file). */
function askPassword(title, text, extra = [], action = t("confirm")) {
  return dialog((d, done) => {
    const pw = input(t("cur_pw"), "password", { autocomplete: "current-password" });
    const err = h("p", { class: "err" });
    const go = btn(action, "primary", async () => {
      go.disabled = true;
      await pause();
      try { await vaultKeyFor(load(), pw.value); }
      catch { go.disabled = false; err.textContent = t("wrong_pw"); return; }
      const extraValues = extra.map((x) => x.querySelector?.("input")?.value ?? x.value);
      done({ pw: pw.value, extra: extraValues });
    });
    pw.addEventListener("keydown", (e) => { if (e.key === "Enter") go.click(); });
    d.append(sheet(h("h2", {}, title), text ? h("p", {}, text) : null, withEye(pw), ...extra, err,
      h("div", { class: "row" }, btn(t("cancel"), "", () => done(null)), go)));
  });
}

async function changePassword() {
  const n1 = withEye(input(t("master_pw"), "password", { autocomplete: "new-password" }));
  const n2 = withEye(input(t("repeat_pw"), "password", { autocomplete: "new-password" }));
  for (;;) {
    const r = await askPassword(t("st_pw"), t("newpw_text", { n: MIN_PASSWORD }), [n1, n2], t("save"));
    if (!r || !vault) return;
    const [a, b] = r.extra;
    if (a.length < MIN_PASSWORD) { await info(t("password"), t("pw_short", { n: MIN_PASSWORD })); continue; }
    if (passwordWeakness(a)) { await info(t("password"), t("pw_weak")); continue; }
    if (a !== b) { await info(t("password"), t("pw_mismatch")); continue; }
    const hideCooking = showCooking();
    await pause();
    try { await vault.changePassword(a); } catch { hideCooking(); return info(t("error"), t("save_err")); }
    hideCooking();
    toast(t("pw_changed"));
    return;
  }
}

async function renewCodes() {
  const r = await askPassword(t("st_codes"), t("codes_new_text"), [], t("make_codes"));
  if (!r || !vault) return;
  let codes;
  if (vault.v < 4) {                                       // opened by fingerprint and still in the old format
    try { await vault.upgrade(r.pw); } catch { return info(t("error"), t("save_err")); }
    return migrated(vault);
  }
  try { codes = await vault.renewRecoveryCodes(); } catch { return info(t("error"), t("save_err")); }
  await showCodes(codes, t("codes_new_title"), t("rc_text"));
}

/** After a fingerprint or face login the password is not known, so an older vault cannot be updated: ask for it. */
async function offerUpgrade() {
  if (!vault || vault.v >= 4) return;
  const r = await askPassword(t("up_title"), t("up_text"), [], t("up_btn"));
  if (!r || !vault) return;
  try { await vault.upgrade(r.pw); } catch { return info(t("error"), t("save_err")); }
  await migrated(vault);
}

const SETTING_KEYS = [THEME_KEY, LOCK_KEY, LEAVE_KEY, "dnm_lang"];
async function resetSettings() {
  if (!(await confirmBox(t("st_reset_set"), t("reset_set_confirm"), t("reset_btn")))) return;
  for (const k of SETTING_KEYS) { try { localStorage.removeItem(k); } catch { /* nothing to do */ } }
  try { native()?.bioDisable?.(); } catch { /* nothing to do */ }
  try { native()?.backupClear?.(); } catch { /* nothing to do */ }
  initLang();
  applyTheme(savedTheme());
  document.querySelectorAll("dialog").forEach((x) => x.close());
  mainScreen(true);
  toast(t("reset_set_done"));
}

async function wipeAll() {
  if (!(await confirmBox(t("st_wipe"), t("wipe_confirm"), t("continue_btn")))) return;
  const word = t("wipe_word");
  const ok = await dialog((d, done) => {
    const box = input(word, "text", { autocomplete: "off", autocapitalize: "characters", spellcheck: "false" });
    const go = btn(t("wipe_go"), "danger", () => done(true), { disabled: true });
    box.addEventListener("input", () => { go.disabled = box.value.trim().toUpperCase() !== word; });
    d.append(sheet(h("h2", {}, t("st_wipe")), h("p", {}, t("wipe_type", { w: word })), box,
      h("div", { class: "row" }, btn(t("cancel"), "", () => done(false)), go)));
  });
  if (!ok) return;
  try { native()?.bioDisable?.(); } catch { /* nothing to do */ }
  try { native()?.backupClear?.(); } catch { /* nothing to do */ }
  try { localStorage.clear(); } catch { /* nothing to do */ }
  try { sessionStorage.clear(); } catch { /* nothing to do */ }
  vault = null;
  wipeClip();
  document.querySelectorAll("dialog").forEach((x) => x.close());
  initLang();
  applyTheme(savedTheme());
  await info(t("st_wipe"), t("wipe_done"));
  setupScreen();
}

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
  if (native()?.saveFile) { tripOut(); native().saveFile("vault.json", text); return; }   // Android app: "save as" window
  const file = new File([text], "vault.json", { type: "application/json" });
  if (matchMedia("(pointer: coarse)").matches && navigator.canShare?.({ files: [file] })) {
    try { await navigator.share({ files: [file], title: "NSS" }); return; }
    catch (e) { if (e.name === "AbortError") return; }         // otherwise download the file
  }
  const url = URL.createObjectURL(file);
  h("a", { href: url, download: "vault.json" }).click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}

// ------------------------------------------------------------------ startup
// NSS never runs inside a frame of another page: that page could hide it and trick taps, or read it if it shares the origin.
if (window.top !== window.self) {
  document.getElementById("app").textContent = "NSS cannot be opened inside another page. / NSS non può essere aperto dentro un'altra pagina.";
  throw new Error("framed");
}
// NSS for phones is the Android app: these files run only inside it (and on this computer, for development and tests).
// Opened from any website, they show a notice instead of a password manager.
if (!native() && !["localhost", "127.0.0.1", "[::1]"].includes(location.hostname)) {
  document.getElementById("app").textContent = "NSS for phones is the Android app: download nss.apk from the project's Releases page. / "
    + "NSS per telefono è l'app Android: scarica nss.apk dalla pagina Releases del progetto.";
  throw new Error("not the Android app");
}
initLang();
applyTheme(savedTheme());
if (load()) loginScreen(); else setupScreen();
for (const ev of ["pointerdown", "pointermove", "keydown", "touchstart", "scroll", "wheel"]) {
  addEventListener(ev, () => { lastActivity = Date.now(); }, { passive: true, capture: true });
}
setInterval(checkIdle, 250);
document.addEventListener("visibilitychange", () => { if (!document.hidden) checkIdle(); });
