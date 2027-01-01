/* NSS - Nonna's Secret Sauce: web version (PWA) and Android app. Same vault.json format as the Python desktop app. */
import {
  BadCredentials, MIN_PASSWORD, Vault, VaultError, fromB64, generatePassword, newRecoveryCodes, newSecret,
  parseBlob, passwordWeakness, provisioningUri, toB64, vaultKeyFor, verifyCode,
} from "./vault.js";
import { LANGS, getLang, initLang, setLang, t } from "./i18n.js";
import { cleanUser, findLogin, normHost, siteMatches, suggestName } from "./match.js";
import { ALL_PASTA, ALL_PASTA_NAMES, COLORS, PASTA, countUse, fills, leastUsed, ranking, uses } from "./sync.js";
import { pastaSvg, ruotaSvg } from "./pasta.js";
import { DriveError, DriveSync } from "./drive.js";
import { sauceRise } from "./sauce.js";
import { marea } from "./marea.js";
import { ICONS } from "./icons.js";
import * as eggs from "./eggs.js";
import { vault as partyVault } from "./festa.js";

const KEY = "dnm_vault_v2";                 // encrypted vault, in the browser's localStorage
const LOCK_KEY = "dnm_autolock";
const GROW_KEY = "nss_grow";                // "off": all the tiles are equal
const HIDE_PASTA = "nss_hide_pasta", HIDE_COLOR = "nss_hide_color";    // what "Personalization" switched off (JSON lists)
const AUTO_KEY = "nss_drive_auto";          // "off": Google Drive only with "Sync now"
const DEVICE_KEY = "nss_device";            // a random name, for the counters of this phone
const NEWS_KEY = "nss_news";                // "on" or "off": a notice when a new version is out (missing: never asked)
const NEWS_AT = "nss_news_at", NEWS_TAG = "nss_news_tag";      // when GitHub answered, and the last release it named
const PAYPAL = "https://www.paypal.com/donate/?hosted_button_id=39GDXY6BY2QYQ";  // for example "https://paypal.me/yourname" (everybody can read it). Empty: no donation button anywhere
// The public part of the key that signs the thank-you codes (the computer has the same in support.py). Empty: no place for a code.
const CODE_KEY = "";
const PAY_AT = "nss_pay_at";                // when the weekly donation notice was last shown
const SVG_NS = "http://www.w3.org/2000/svg";
const AUTOLOCK = { 1: 60, 5: 300, 10: 600, 15: 900, 30: 1800, off: 0 };   // key -> seconds of inactivity (off: never, after a warning)
const APP_VERSION = "2.1.1";
const CLIP_SECONDS = 30;

let cardAt = 0;                              // when the Google Drive card was last refreshed ("synced 3 min ago")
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
/** A button that is only an icon: its name is for the screen reader and for the mouse that stops on it. */
const setIcon = (b, icon, name) => { b.replaceChildren(iconSpan(icon)); b.title = name; b.setAttribute("aria-label", name); return b; };
const setEye = (b, shown) => setIcon(b, shown ? "eye_off" : "eye", t(shown ? "hide_pw" : "show_pw"));
const withEye = (inp) => {                   // password box with a show / hide button
  const eye = setEye(h("button", { type: "button", class: "eye" }), false);
  eye.addEventListener("click", () => {
    const show = inp.type === "password";
    inp.type = show ? "text" : "password";
    setEye(eye, show);
  });
  return h("div", { class: "pwwrap" }, inp, eye);
};
let goBack = null;                           // what Android's Back button does on this screen (first run)
const mount = (...nodes) => { goBack = null; document.getElementById("app").replaceChildren(...nodes); document.body.classList.toggle("in-setup", !!document.querySelector("#app > .setup")); };

// Light or dark: the round sun and moon button at the top right.
const isLight = () => document.documentElement.dataset.theme === "light";
function applyTheme() {
  document.querySelector('meta[name="theme-color"]').content = isLight() ? "#FAF5EF" : "#000000";
  document.querySelector('meta[name="color-scheme"]').content = isLight() ? "light" : "dark";
  window.DNMNative?.setTheme?.(isLight());                  // Android's own bars and the box under a login field follow
}
function themeButton(cls = "") {
  const b = h("button", { type: "button", class: `theme ${cls}` });
  const draw = () => {
    b.setAttribute("aria-label", t(isLight() ? "theme_dark" : "theme_light"));
    b.replaceChildren(h("span", {}, iconSpan(isLight() ? "sun" : "moon").firstElementChild));
  };
  b.addEventListener("theme", draw);
  b.addEventListener("click", () => {
    if (isLight()) delete document.documentElement.dataset.theme; else document.documentElement.dataset.theme = "light";
    try { localStorage.setItem("nss_theme", isLight() ? "light" : "dark"); } catch {}
    applyTheme(); draw();
  });
  draw();
  return b;
}
applyTheme();
// Changed in the other window (the app, or the autofill sheet over the browser): this one follows at once.
function followTheme() {
  let light; try { light = localStorage.getItem("nss_theme") === "light"; } catch { return; }
  if (light === isLight()) return;
  if (light) document.documentElement.dataset.theme = "light"; else delete document.documentElement.dataset.theme;
  applyTheme();
  document.querySelectorAll("button.theme").forEach((b) => b.dispatchEvent(new Event("theme")));
}
addEventListener("storage", followTheme);
document.addEventListener("visibilitychange", followTheme);
const pause = (ms = 40) => new Promise((r) => setTimeout(r, ms));    // lets the screen repaint before Argon2 runs
const errText = (e, fallback) => (e instanceof VaultError ? t("err_" + e.message) : fallback);

const load = () => { try { return localStorage.getItem(KEY); } catch { return null; } };
const store = async (text) => { localStorage.setItem(KEY, text); seen = text; };

function dialog(build) {                     // modal window; resolves with the value passed to done()
  return new Promise((resolve) => {
    const d = h("dialog");
    let result = null, leaving = false;
    d.addEventListener("close", () => { d.remove(); resolve(result); });
    d.leave = async (value = null) => {      // it goes away with a short movement; lock() closes it at once instead
      if (leaving) return;
      leaving = true; result = value;
      d.classList.add("leaving");            // no second touch while it leaves
      const low = d.matches(".bottom, .low");
      glide(d, [{ opacity: 1 }, { opacity: 0 }], 160, { pseudoElement: "::backdrop" });
      await glide(d, low ? [{ transform: "none" }, { transform: "translateY(100%)" }] : [{ opacity: 1, transform: "none" }, { opacity: 0, transform: "scale(.97)" }],
        low ? 160 : 110, { easing: "cubic-bezier(.4, 0, 1, 1)" });
      d.close();
    };
    build(d, d.leave);
    d.addEventListener("cancel", (ev) => { if (ev.defaultPrevented) return; ev.preventDefault(); d.leave(); });      // Escape and Back; after build, so a window can refuse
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

// The autofill window of the app is another copy of this page: what it saved must not be lost when this one saves.
let seen = null;                             // the vault file as this page last wrote or read it
async function catchUp() {
  const text = load();
  if (!vault || !text || text === seen) return;
  const v = vault;
  try {
    const { changed } = await v.mergeText(text);
    seen = text;
    if (changed && v === vault) redraw(true);
  } catch { if (v === vault) lock(); }       // it became another vault (restored or updated there): unlock it again
}
async function persist() {
  if (!vault) return false;
  try { await catchUp(); if (!vault) return false; await vault.save(); }
  catch { await info(t("error"), t("save_failed")); return false; }
  sync.soon();
  return true;
}
/** The vault is open. */
function opened(v) {
  vault = v;
  seen = load();
  sizes = null;
  fresh = true;
  lastActivity = Date.now();
  newsHidden = payOpen = false;              // "Later" lasts until NSS is opened again
  newsCheck();
}

// ------------------------------------------------------------------ is there a new version? (Android app: News.java)
let newsHidden = false, newsBusy = false;
const canNews = () => !!native()?.news;
const kept = (key) => { try { return localStorage.getItem(key); } catch { return null; } };
const keep = (key, value) => { try { localStorage.setItem(key, value); } catch { /* nothing to do */ } };
/** "v2.10.0" -> [2, 10, 0], or null if it is not a version. */
const versionOf = (tag) => { const m = /^v?(\d{1,4})\.(\d{1,4})(?:\.(\d{1,4}))?$/.exec(tag ?? ""); return m && m.slice(1).map((x) => Number(x ?? 0)); };
/** The number to show if "tag" is newer than this NSS, otherwise "". */
function newerThanThis(tag) {
  const a = versionOf(tag), b = versionOf(APP_VERSION), i = a ? a.findIndex((x, k) => x !== b[k]) : -1;
  return i >= 0 && a[i] > b[i] ? a.join(".") : "";
}
/** Once a day, if the person said yes. byHand: now, and with an answer in any case. */
async function newsCheck(byHand = false) {
  const age = Date.now() - Number(kept(NEWS_AT) ?? 0);
  if (newsBusy || !canNews() || (!byHand && (kept(NEWS_KEY) !== "on" || (age >= 0 && age < 86400000) || autofillCtx()?.mode === "fill"))) return;
  newsBusy = true;
  let tag = "";
  try { tag = await appCall((key) => native().news(key), 40000); } catch { /* no network: it is not a problem */ }
  newsBusy = false;
  if (!versionOf(tag)) tag = "";
  if (tag) { keep(NEWS_TAG, tag); keep(NEWS_AT, Date.now()); drawNews(); }
  if (!byHand || !vault) return;
  const v = newerThanThis(tag);
  if (v) { if (await confirmBox(t("st_news"), t("news_ask", { v }), t("news_see"))) openNews(); }
  else if (tag) toast(t("news_none"));
  else await info(t("st_news"), t("news_fail"));
}
/** "Offer a pack of pasta": the PayPal page, in the browser. NSS never sees the payment. */
const canPay = () => /^https:\/\/(paypal\.me|www\.paypal\.com)\//.test(PAYPAL);
function payButton(then) {
  return h("button", { type: "button", class: "primary big pay", onclick: () => {
    tripOut();
    if (native()) { try { native().openPayPal(PAYPAL); } catch { /* nothing to do */ } } else window.open(PAYPAL, "_blank", "noopener");
    then?.();
  } }, iconSpan("paypal"), h("span", {}, t("pay_btn")));
}
let payOpen = false;
/** The notice above the accounts: once a week, until it is closed or NSS locks. Never together with the one of a new version. */
function drawPay() {
  const box = document.getElementById("pay");
  if (!box) return;
  const now = Date.now(), at = Number(kept(PAY_AT) ?? NaN);
  if (canPay() && !(at <= now)) keep(PAY_AT, now);                          // the first week starts at the first use
  const free = canPay() && document.getElementById("news").hidden;
  if (free && !payOpen && now - at >= 7 * 86400000) { payOpen = true; keep(PAY_AT, now); }
  box.hidden = !free || !payOpen;
  const close = () => { payOpen = false; drawPay(); };
  box.replaceChildren(...(box.hidden ? [] : [h("b", {}, t("pay_title")), h("p", {}, t("pay_text")), h("div", { class: "stack" }, payButton(close), btn(t("pay_no"), "", close))]));
}
/** Everything is ready. The only page of the first run that mentions the donation. */
function endPage(hello) {
  if (!vault || !canPay()) return Promise.resolve(false);
  return new Promise((done) => setupPage({}, logoStage(130), ...heading(hello || t("end_title"), t("end_text")), h("div", { class: "stack" },
    btn(t("end_go"), "primary big", () => done(true)), h("p", { class: "muted" }, t("pay_free")), payButton())));
}
function openNews() { tripOut(); try { native().openReleases(); } catch { /* nothing to do */ } }
/** The notice above the accounts. It comes back every time NSS is opened, until the new version is installed. */
function drawNews() {
  const box = document.getElementById("news"), v = newerThanThis(kept(NEWS_TAG));
  if (!box) return;
  box.hidden = !v || newsHidden || !canNews() || kept(NEWS_KEY) !== "on";
  box.replaceChildren(...(box.hidden ? [] : [h("b", {}, t("news_out", { v })), h("p", {}, t("news_have", { v: APP_VERSION })),
    h("div", { class: "two" }, btn(t("news_see"), "primary", openNews), btn(t("later"), "", () => { newsHidden = true; drawNews(); }))]));
  drawPay();
}
/** The last question of the first run, on every device. */
function newsQuestion() {
  if (!vault || !canNews() || kept(NEWS_KEY)) return Promise.resolve();
  return new Promise((done) => {
    const answer = (value) => () => { keep(NEWS_KEY, value); newsCheck(); done(); };
    setupPage({}, bigIcon("bell"), ...heading(t("news_title"), t("news_text")), h("div", { class: "stack" }, h("p", { class: "note" }, t("news_note")),
      btn(t("news_yes"), "primary big", answer("on")), btn(t("news_no"), "outline big", answer("off")), h("p", { class: "muted" }, t("news_change"))));
  });
}

// ------------------------------------------------------------------ Google Drive (Android app)
// Android signs in and talks to Google (Drive.java). It only gets the encrypted text; the rules are in drive.js.
const driveWaiting = new Map();
let driveCount = 0;
window.nssDrive = (r) => { const w = driveWaiting.get(r?.id); driveWaiting.delete(r?.id); w?.(r); };      // called by the app
const canDrive = () => !!native()?.drive;
const driveAccount = () => { try { return native()?.driveAccount?.() ?? ""; } catch { return ""; } };
const driveCall = (op, id = "", text = "") => appCall((key) => native().drive(op, id, text, key), op === "connect" ? 600000 : 60000);   // connect: a person is choosing an account, no hurry
/** Asks the Android side something that takes time: ask(key) starts it, and the answer comes to window.nssDrive with that key. */
function appCall(ask, ms) {
  return new Promise((resolve, reject) => {
    const key = ++driveCount;
    const timer = setTimeout(() => { driveWaiting.delete(key); reject(new DriveError("offline")); }, ms);
    driveWaiting.set(key, (r) => { clearTimeout(timer); if (r.ok) resolve(r.value); else reject(new DriveError(r.error || "server")); });
    try { ask(key); } catch { driveWaiting.delete(key); clearTimeout(timer); reject(new DriveError("server")); }
  });
}
const driveAuto = () => { try { return localStorage.getItem(AUTO_KEY) !== "off"; } catch { return true; } };
const sync = new DriveSync({
  getVault: () => (vault && vault.v >= 4 && !vault.pendingCodes ? vault : null), call: driveCall, on: () => canDrive() && !!driveAccount() && autofillCtx()?.mode !== "fill",
  changed: (accounts) => redraw(accounts), idle: () => Date.now() - lastActivity, auto: driveAuto, before: catchUp,
});
const driveError = (e) => (e.kind === "cancelled" ? undefined
  : info(t("gd_title"), t("gd_err_" + ({ offline: "offline", auth: "auth", setup: "setup" }[e.kind] ?? "server"))));
/** Android's list of Google accounts, then Google's question. True if NSS may use its folder. */
async function driveConnect() {
  tripOut();
  try { await driveCall("connect"); return true; } catch (e) { await driveError(e); return false; } finally { tripOut(); }
}
async function driveOn() {
  if (vault && vault.v < 4) await offerUpgrade();
  if (!vault || vault.v < 4 || !(await driveConnect())) return;
  sync.reset();
  toast(t("gd_connected"));
  redraw(false);
}
async function driveOff() {
  const act = await dialog((d, done) => d.append(sheet(h("h2", {}, t("gd_bye_title")), h("p", {}, t("gd_bye_text")),
    btn(t("gd_disconnect"), "primary big", () => done("off")), btn(t("gd_bye_delete"), "danger big", () => done("delete")), btn(t("cancel"), "link", () => done(null)))));
  if (!act || !vault) return;
  const ok = await sync.disconnect(act === "delete");
  if (ok) toast(t("gd_bye_done")); else await info(t("gd_title"), t("gd_bye_fail"));
  redraw(false);
}
/** On Google Drive there is a vault with another password: it is opened, and this phone joins it. */
function driveJoin() {
  return dialog((d, done) => {
    const pw = input(t("master_pw"), "password"), boxes = codeBoxes(() => go.click()), err = h("p", { class: "err", hidden: true });
    const say = (text) => { err.hidden = false; err.textContent = text; };
    const go = btn(t("gd_open"), "primary big", async () => {
      const wait = lockedUntil - Date.now();
      if (wait > 0) return say(t("wait_msg", { s: Math.ceil(wait / 1000) }));
      go.disabled = true; go.textContent = t("verifying"); await pause();
      let ok = false;
      try { ok = await sync.join(pw.value, boxes.value()); }
      catch (e) { if (!(e instanceof BadCredentials)) { go.disabled = false; go.textContent = t("gd_open"); return say(errText(e, t("save_err"))); } }
      go.disabled = false; go.textContent = t("gd_open");
      if (!ok) { fails++; lockedUntil = Date.now() + Math.min(2 ** fails, 60) * 1000; return say(t("invalid_creds")); }
      fails = 0;
      done(true);
      const bio = !!bioMode();
      if (bio) { try { native().bioDisable(); } catch { /* nothing to do */ } }           // its key was the one of the old vault
      sizes = null;
      redraw(true);
      if (bio) await info(t("gd_joined"), t("migr_bio")); else toast(t("gd_joined"));
    });
    pw.addEventListener("keydown", (e) => { if (e.key === "Enter") go.click(); });
    d.append(sheet(h("h2", {}, t("gd_join_title")), h("p", {}, t("gd_join_text")), h("div", { class: "stack" }, withEye(pw), boxes.el, err, go), btn(t("cancel"), "link", () => done(null))));
  });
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

/** Copies text; if wipe, the clipboard is cleared after 30 s (if the system allows it). False: it was not possible, and the person knows. */
async function writeSecret(text, wipe = true) {
  if (!(await writeClip(text))) { await info(t("error"), t("clip_failed")); return false; }
  clearTimeout(wipeTimer);
  copiedAt = wipe ? Date.now() : 0;
  if (wipe) wipeTimer = setTimeout(() => { wipeClip(); copiedAt = 0; }, CLIP_SECONDS * 1000);
  return true;
}
async function copy(text, titleKey, wipe) {
  if (await writeSecret(text, wipe)) toast(t(titleKey), wipe ? CLIP_SECONDS : 0);
}

window.dnmSaved = (ok) => (ok ? toast(t("toast_saved")) : info(t("error"), t("save_err")));   // called by the Android app

// ------------------------------------------------------------------ language, auto-lock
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
window.nssAway = (gone) => {                               // called by the Android app (onStop / onStart)
  away(!!gone);
  if (!gone && vault) { catchUp(); if (driveAuto()) sync.next = 0; }                 // back in NSS: at once the news from the other devices
};
/** Android's Back button. True: NSS did something with it. */
window.nssBack = () => {
  const d = [...document.querySelectorAll("dialog[open]")].pop();
  if (d) { if (d.dispatchEvent(new Event("cancel", { cancelable: true }))) d.close(); return true; }      // our windows answer by leaving
  if (goBack) { goBack(); return true; }
  if (rerender === dataSettings || rerender === resetPage) { settingsScreen(); return true; }
  if (rerender === settingsScreen) { mainScreen(true); return true; }
  return false;
};
document.addEventListener("visibilitychange", () => away(document.hidden));
const savedAutolock = () => { try { const v = localStorage.getItem(LOCK_KEY); return v in AUTOLOCK ? v : "5"; } catch { return "5"; } };

// The language: a filled circle as large as the sun and moon one. A tap changes to the other language.
function langButton(cls = "") {
  const other = Object.keys(LANGS).find((code) => code !== getLang());
  return h("button", { type: "button", class: `lang ${cls}`, "aria-label": `${t("lang_aria")}: ${LANGS[other]}`, onclick: () => changeLanguage(other) },
    h("span", {}, getLang().toUpperCase()));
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
const EASE = "cubic-bezier(.2, .8, .2, 1)";
/** One short movement, 110 to 280 ms. Never with "Remove animations" on, and never in the autofill window, where only speed counts. */
function glide(el, frames, ms, more = {}) {
  if (!el?.animate || reducedMotion() || document.hidden || autofillCtx()?.mode === "fill") return Promise.resolve();
  try {
    const a = el.animate(frames, { duration: ms, easing: EASE, fill: "both", ...more });
    return Promise.race([a.finished.catch(() => {}), pause(ms + (more.delay ?? 0) + 80)]).then(() => { if (el.isConnected && !el.open) a.cancel(); });
  } catch { return Promise.resolve(); }
}
const onScreen = (r) => r.bottom > -100 && r.top < innerHeight + 100;

/** The big logo. It stands still: it only shakes when the login is wrong. */
function logoStage(size = 176) {
  const st = h("div", { class: "logo-stage", "aria-hidden": "true" });
  st.style.setProperty("--size", `${size}px`);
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
/** What this phone can use, among those saved in it: "f" fingerprint, "v" face, "fv" both, "" nothing. */
const bioKinds = () => {
  try { if (native()?.bioKinds) return native().bioKinds(); } catch { /* nothing to do */ }
  return bioStatus() === "off" ? "f" : quickStatus() === "off" ? "v" : "";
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
  const sub = ctx?.domain ? t(ctx.mode === "save" ? "af_save_for" : "bio_sub_fill", { d: normHost(ctx.domain) }) : t(bioMode() === "quick" ? "quick_sub" : "bio_sub");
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
  opened(v);
  await (ctx ? afterLogin() : marea(afterLogin, { still: reducedMotion() }));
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
    d.classList.add("low");
    d.append(sheet(bigIcon(quick ? "glance" : "finger"), h("h2", {}, name), h("p", {}, t(quick ? "quick_enable_text" : "bio_enable_text")),
      quick ? h("p", { class: "muted" }, t("quick_weak")) : null,
      other && other !== kind ? h("p", { class: "muted" }, t(quick ? "quick_replaces" : "bio_replaces")) : null, withEye(pw), err, go,
      quick && bioStatus() === "off" ? btn(t("way_use_finger"), "link red", () => done("finger")) : null,
      btn(t("cancel"), "link", () => done(null))));
    setTimeout(() => pw.focus(), 50);
  });
  if (raw === "finger") return bioSetup("strong");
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
const COOK_MIN_MS = 1200;                    // long enough not to flash; the tip waits under the accounts

function showCooking() {                     // overlay: the typed values underneath stay untouched
  const holder = potNode({ ladle: true, width: 250 });
  if (matchMedia("(prefers-reduced-motion: reduce)").matches) holder.querySelectorAll("animate").forEach((a) => a.remove());
  const box = h("div", { class: "cook", role: "status", "aria-live": "polite" },
    holder,
    h("div", { class: "cook-title" }, t("cook_title")));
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
  if (overlay()) {                                         // over the browser: only Android's fingerprint window, with the website behind it
    mount(h("button", { type: "button", class: "over-gate", "aria-label": t("bio_title"), onclick: bioLogin }));
    setTimeout(() => { if (rerender === bioGate && !document.hidden) bioLogin(); }, 60);
    return;
  }
  const st = logoStage();
  st.addEventListener("click", bioLogin);                 // a tap on the logo asks again
  mount(h("div", { class: "center login gate reveal" }, st,
    h("div", { class: "brand" }, "NSS"), h("div", { class: "subtitle" }, "Nonna's Secret Sauce")));
  setTimeout(() => { if (rerender === bioGate && !document.hidden) bioLogin(); }, rise ? 1300 : 350);   // after the sauce has drained
}
document.addEventListener("visibilitychange", () => {     // back in the app: the fingerprint window comes back too
  if (!document.hidden && rerender === bioGate && !vault) setTimeout(() => { if (!document.hidden && rerender === bioGate) bioLogin(); }, 250);
});

/** The login that Android handed over after "Save", or null. */
function pendingLogin() {
  try { const s = native()?.pendingSave?.(), p = s ? JSON.parse(s) : null; return p && normHost(p.domain) ? p : null; } catch { return null; }
}
let saveDraft = null;                        // the login confirmed on the card: stored as soon as NSS is unlocked

/** Android has just asked "Save?": NSS's card over the website. What will be saved is on it, and one tap unlocks and saves. */
function saveCard(p) {
  rerender = () => saveCard({ ...p, user: user.value });
  const user = input(t("username"), "text", { value: cleanUser(p.user) || null, readonly: !!cleanUser(p.user), maxlength: 300 });
  const pass = input(t("password"), "password", { value: p.pass, readonly: true });
  const edit = setIcon(h("button", { type: "button", class: "eye", onclick: () => { user.readOnly = false; user.focus(); user.select(); } }), "pencil", t("edit_user"));
  mount(h("div", { class: "center login" }, overHead(t("save_card_title"), normHost(p.domain)),
    h("div", { class: "stack" },
      h("label", { class: "field" }, t("username"), h("div", { class: "pwwrap" }, user, edit)),
      h("label", { class: "field" }, t("password"), withEye(pass)),
      btn(t(bioMode() === "strong" ? "save_finger" : "save_unlock"), "primary big", () => { saveDraft = { ...p, user: user.value }; loginScreen(); }),
      btn(t("dont_save"), "link", () => { try { native()?.clearPendingSave?.(); } catch { /* nothing to do */ } leaveOverlay(); }))));
}

function loginScreen() {
  if (!saveDraft && autofillCtx()?.mode === "save") { const p = pendingLogin(); if (p) return saveCard(p); }
  if (!pwMode && bioMode()) return bioGate();
  rerender = loginScreen;
  const pw = input(t("master_pw"), "password");
  pw.addEventListener("input", () => stage()?.classList.toggle("typing", pw.value.length > 0));
  const boxes = codeBoxes(() => go.click());
  const go = btn(t("login"), "primary big", () => login(false, pw, boxes.value, go));
  pw.addEventListener("keydown", (e) => { if (e.key === "Enter") go.click(); });
  const ctx = autofillCtx();
  if (overlay()) {
    mount(h("div", { class: "center login" }, overHead(t("bio_title"), t(ctx.mode === "save" ? "af_save_for" : "af_fill_for", { d: normHost(ctx.domain) })),
      h("div", { class: "stack" }, withEye(pw), boxes.el, go, btn(t("help"), "link", () => helpWindow()), btn(t("cancel"), "link", leaveOverlay))));
    return;
  }
  mount(helpButton(() => helpWindow()), themeButton("corner"), langButton("corner"), h("div", { class: "center login reveal" },
    logoStage(),
    h("div", { class: "brand" }, "NSS"),
    h("div", { class: "subtitle" }, "Nonna's Secret Sauce"),
    h("p", { class: "muted" }, t("login_hint")),
    h("div", { class: "stack" }, withEye(pw), boxes.el, go)));
}

// ------------------------------------------------------------------ Help: lost Authenticator, lost password, restore from a backup
const iconSpan = (icon) => {                  // static, trusted markup
  const s = h("span", { class: "st-ic", "aria-hidden": "true" });
  s.innerHTML = `<svg viewBox="0 0 24 24">${ICONS[icon]}</svg>`;
  return s;
};
const REPO = "https://github.com/ddoc36/nonnas_secret_sauce";
const guideUrl = () => REPO + (getLang() === "it" ? "/blob/main/README.it.md" : "#readme");
/** The browser of the phone opens it: the app itself never leaves its own page. */
function openGitHub(url) {
  if (native()?.openGitHub) { try { native().openGitHub(url); } catch { /* nothing to do */ } } else window.open(url, "_blank", "noopener");
}
// ------------------------------------------------------------------ the two formats that have to be found
const found = (p) => { try { return localStorage.getItem("nss_" + p) === "1"; } catch { return false; } };
const unlock = (p) => { try { localStorage.setItem("nss_" + p, "1"); } catch { /* it stays for this time only */ } };
let taps = 0, tapped = 0;
/** Five taps in a row on the version: the panzerotto. */
function versionTap() {
  const now = Date.now();
  taps = now - tapped < 1500 ? taps + 1 : 1;
  tapped = now;
  if (taps < 5) return;
  taps = 0;
  unlock("panzerotto");
  party("panzerotto", t("egg_panz_title"), t("egg_panz_text"));
}
/** A format was found: the animation goes on until "Claim". */
function party(pasta, title, text) {
  return dialog((d, done) => {
    d.classList.add("egg");
    let scene = partyVault(pasta);
    d.append(h("div", { class: "sheet" }, scene, h("div", { class: "egg-after" }, h("h2", {}, title), h("p", {}, text),
      btn(t("redeem"), "primary", () => done(true)))));
    if (matchMedia("(prefers-reduced-motion: reduce)").matches) return;
    const words = d.querySelector(".egg-after");
    const again = setInterval(() => {                    // from the start: the lock alone, the words after it opens
      const next = partyVault(pasta); scene.replaceWith(next); scene = next;
      words.classList.remove("egg-after"); void words.offsetWidth; words.classList.add("egg-after");
    }, 6000);
    d.addEventListener("close", () => clearInterval(again));
  });
}
/** Is the project among the ones this GitHub user has starred? The phone asks GitHub: only the name goes there. */
const hasStar = async (user) => (await appCall((key) => native().starred(key, user), 60000)) === "yes";
/** A window to get the stelline: a star on GitHub, then the name to look for it. True when it was found. */
function starDialog() {
  return dialog((d, done) => {
    const user = input(t("star_user"), "text", { autocapitalize: "none", autocomplete: "off", spellcheck: "false" });
    const say = h("p", { role: "status" });
    const check = btn(t("star_check"), "primary big", async () => {
      const name = user.value.trim();
      if (!/^[A-Za-z0-9-]{1,39}$/.test(name)) { say.textContent = t("star_no"); return; }
      check.disabled = true; say.textContent = "…";
      try {
        if (await hasStar(name)) { unlock("stellina"); await party("stellina", t("star_done"), t("star_ok")); return done(true); }
        say.textContent = t("star_no");
      } catch { say.textContent = t("star_offline"); }
      check.disabled = false;
    });
    d.append(h("div", { class: "sheet" }, h("h2", {}, t("star_title")), h("p", {}, t("star_text")),
      h("div", { class: "stack" }, h("button", { type: "button", class: "guide", onclick: () => openGitHub(REPO) }, iconSpan("github"), t("star_open")), user, check),
      say, btn(t("close"), "link", () => done(false))));
  });
}
/** Is this the thank-you code of a donation, "NSS-<reference>.<signature>"? Checked on the phone, without internet. */
async function goodCode(text) {
  const m = /^NSS-([A-Z0-9]{4,24})\.([A-Za-z0-9_-]{86})$/.exec(text.replace(/\s+/g, ""));
  if (!m || !CODE_KEY) return false;
  const raw = (s) => Uint8Array.from(atob(s.replace(/-/g, "+").replace(/_/g, "/")), (c) => c.charCodeAt(0));
  try {
    const key = await crypto.subtle.importKey("raw", raw(CODE_KEY), { name: "ECDSA", namedCurve: "P-256" }, false, ["verify"]);
    return await crypto.subtle.verify({ name: "ECDSA", hash: "SHA-256" }, key, raw(m[2]), new TextEncoder().encode("nss-donazione-1|" + m[1]));
  } catch { return false; }
}
/** The window for the code: the medaglione. True when the code was good. */
function codeDialog() {
  return dialog((d, done) => {
    const code = input(t("code_field"), "text", { autocapitalize: "off", autocomplete: "off", spellcheck: "false", maxlength: 200 });
    const say = h("p", { role: "status" });
    const check = btn(t("redeem"), "primary big", async () => {
      if (!(await goodCode(code.value))) { say.textContent = t("code_bad"); return; }
      unlock("medaglione"); await party("medaglione", t("egg_med_title"), t("egg_med_text")); done(true);
    });
    d.append(h("div", { class: "sheet" }, h("h2", {}, t("code_title")), h("p", {}, t("code_text")),
      h("div", { class: "stack" }, code, check), say, btn(t("close"), "link", () => done(false))));
  });
}
const helpButton = (onclick) => h("button", { type: "button", class: "help", onclick }, iconSpan("help"), t("help"));
const closeDialogs = () => document.querySelectorAll("dialog").forEach((d) => d.close());

// Where a login reads and writes: the vault of this phone, or a backup being restored. The backup is a copy in memory: only when
// someone has really logged in to it does it take the place of the vault (putInPlace).
const phoneVault = () => ({ text: load(), save: store });
function backupVault(text, name) {
  const src = { text, name, save: async (x) => { src.text = x; } };
  return src;
}

let driveFresh = false;                       // the Google account was connected only to restore from it
const ASIDE = `${KEY}_before_`;               // + date: the vaults replaced by a restore (the last 3)
/** The backup becomes the vault. Returns what to tell the person; throws if there is no room to write. */
function putInPlace(v, src) {
  const previous = load();
  if (previous) {
    localStorage.setItem(ASIDE + Date.now(), previous);
    Object.keys(localStorage).filter((k) => k.startsWith(ASIDE)).sort().slice(0, -3).forEach((k) => localStorage.removeItem(k));
  }
  if (vault) vault._save = async () => {};                             // the vault that was open must not be written back over this one
  localStorage.setItem(KEY, src.text);
  v._save = store;
  driveFresh = false;
  try { native()?.bioDisable?.(); } catch { /* nothing to do */ }     // the fingerprint was set up for the old vault
  return t("restore_done");
}

/** The window behind the Help button. first: "menu" or "restore" (Settings). found: the vault of the first run that has to be opened. */
function helpWindow(first = "menu", found = null) {
  return dialog((d, done) => {
    const box = h("div", { class: "sheet" });
    d.append(box);
    let src = found;                           // the backup being restored
    const page = (title, ...kids) => box.replaceChildren(h("h2", {}, title), ...kids.filter(Boolean));
    const fileLine = () => (src ? h("p", {}, h("b", {}, t("restore_file", { f: src.name }))) : null);
    const back = () => btn(t("back"), "link", () => (src && !found ? restore() : menu()));
    const onEnter = (go, ...els) => els.forEach((el) => el.addEventListener("keydown", (e) => { if (e.key === "Enter") go.click(); }));
    const code = (label) => input(t(label), "text", { autocapitalize: "characters" });

    function menu() {
      src = found;
      const opt = (icon, title, need, go) => h("button", { type: "button", class: `opt dot ${icon}`, onclick: go }, iconSpan(icon),
        h("span", { class: "st-text" }, h("span", { class: "st-title" }, t(title)), h("span", { class: "st-sub" }, t("need", { x: t(need) }))));
      page(t("help_title"), opt("authenticator", "lost_auth", "auth_need", lostAuth), opt("password", "forgot_pw", "forgot_need", forgot),
        autofillCtx() || found ? null : opt("backup", "restore_title", "restore_need", restore),
        autofillCtx() ? null : h("button", { type: "button", class: "guide", onclick: () => openGitHub(guideUrl()) }, iconSpan("github"), t("gh_guide")),
        btn(t("close"), "link", () => done(null)));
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
        driveFresh = false;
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
      const cloud = canDrive() ? btn(t("restore_drive"), "outline big", async () => {
        const had = driveAccount();
        cloud.disabled = true;
        if (!had && await driveConnect()) driveFresh = true;
        if (driveAccount()) {
          try {
            const f = await driveCall("find");
            if (!f) await info(t("gd_title"), t("gd_none"));
            else { const text = await driveCall("read", f.id); parseBlob(text); src = backupVault(text, "Google Drive"); }
          } catch (e) { await (e instanceof DriveError ? driveError(e) : info(t("error"), errText(e, t("file_read_err")))); }
        }
        restore();
      }) : null;
      const form = [];
      if (src) {
        const pw = input(t("restore_pw"), "password"), boxes = codeBoxes(() => go.click());
        const go = btn(t("restore_go"), "primary big", () => login(false, pw, boxes.value, go, src));
        onEnter(go, pw);
        form.push(withEye(pw), boxes.el, go, btn(t("restore_forgot"), "link", forgot), btn(t("restore_lost"), "link", lostAuth));
      }
      page(t("restore_title"), h("p", {}, t("restore_text")), h("p", {}, h("b", {}, t("need", { x: t("restore_need") }))), h("div", { class: "stack" }, cloud, pick, ...form),
        first === "menu" ? btn(t("back"), "link", menu) : btn(t("close"), "link", () => done(null)));
    }
    ({ menu, restore })[first]();
  }).then((r) => { if (!found) dropDrive(); return r; });      // nothing was restored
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
  opened(v);
  const minWait = autofillCtx() ? 0 : COOK_MIN_MS;          // filling a website: straight on
  await new Promise((r) => setTimeout(r, Math.max(0, minWait - (Date.now() - started))));
  if (!autofillCtx() && !restored && !recovery && !v.newCodes && !src.first) {      // nothing to say first: straight into the app
    return marea(() => { hideCooking(); closeDialogs(); return afterLogin(); }, { still: reducedMotion() });
  }
  hideCooking();
  closeDialogs();
  if (restored && !src.first) await info(t("restore_title"), restored);
  if (recovery) await info(t("recovery_title"), t("recovery_used", { n: left }));
  if (v.newCodes) await migrated(v);
  if (src.first) return arrived();
  afterLogin();
}

/** First run: the vault of another device is now here too. */
async function arrived() {
  await wayIn();
  await newsQuestion();
  const said = await endPage(t("first_done"));
  if (!vault) return;
  if (!said) toast(t("first_done"));
  afterLogin();
}

/** A vault of NSS 1.0 or 1.1 was just turned into the 1.2 format: show its new recovery codes once. */
async function migrated(v) {
  const codes = v.newCodes;
  v.newCodes = null;
  let bio = false;
  if (bioMode()) { try { native().bioDisable(); bio = true; } catch { /* nothing to do */ } }   // the stored key was the old one
  await showCodes(codes, t("codes_new_title"), t("migr_text") + (bio ? "\n\n" + t("migr_bio") : ""));
}

/** Shows recovery codes once, with Copy, Print and an "I've saved them" check. */
function showCodes(codes, title, text) {
  return dialog((d, done) => {
    const ok = btn(t("done"), "primary big", () => done(true), { disabled: true });
    const saved = h("input", { type: "checkbox", onchange: () => { ok.disabled = !saved.checked; } });
    d.addEventListener("cancel", (e) => e.preventDefault());           // Esc / Back cannot skip them
    d.append(sheet(h("h2", {}, title), h("p", {}, text), ...codesKit(codes),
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
    opened(v);
    if (restored && !src.first) await info(t("restore_title"), restored);
    if (v.newCodes) await migrated(v);                     // a vault of NSS 1.1: every old code was replaced
    else await info(t("newpw_title"), t(two ? "newpw_done2" : "newpw_done", { n: left }));
    if (src.first) return arrived();
    afterLogin();
  });
  mount(h("div", { class: "center login reveal" },
    logoStage(130), h("div", { class: "title" }, t("newpw_title")),
    h("p", { class: "muted" }, t("newpw_text", { n: MIN_PASSWORD })),
    h("div", { class: "stack" }, withEye(p1), withEye(p2), go)));
}

// ------------------------------------------------------------------ first run: one thing at a time
/** An empty page: Back at the top left, how far we are at the top right. */
function setupPage({ step = 0, total = 0, back = null, lang = false }, ...kids) {
  if (!lang) rerender = null;
  mount(h("div", { class: "setup" },
    h("div", { class: "setup-top" }, back ? btn("‹ " + t("back"), "link", back) : h("span"),
      total ? h("div", { class: "prog" }, ...Array.from({ length: total }, (_, i) => h("i", { class: i < step ? "on" : "" })), h("span", {}, t("step_of", { n: step, m: total })))
        : lang ? h("div", { class: "setup-end" }, langButton(), themeButton()) : null),
    h("div", { class: "setup-mid reveal" }, ...kids)));
  goBack = back;
  scrollTo(0, 0);
}
const heading = (text, sub) => [h("h1", { class: "title" }, text), sub ? h("p", { class: "muted" }, sub) : null];
const bigIcon = (icon) => { const s = iconSpan(icon); s.classList.add("badge"); return s; };
/** Big buttons side by side: [icon, title, what happens, onclick]. */
const choices = (...list) => h("div", { class: "choices" }, ...list.map(([icon, title, sub, go]) =>
  h("button", { type: "button", class: "choice", onclick: go }, iconSpan(icon), h("b", {}, title), h("span", {}, sub))));

/** The first question: a new vault, or the one that is already on another device? */
function setupScreen() {
  rerender = setupScreen;
  dropDrive();
  setupPage({ lang: true }, logoStage(130), ...heading(t("first_title"), t("first_ask")),
    choices(["pantry", t("first_new"), t("first_new_sub"), () => passwordScreen()], ["cloud", t("first_have"), t("first_have_sub"), findScreen]),
    btn(t("first_file"), "link", fromFile));
}

// -- the vault is already on another device
let dropping = Promise.resolve();
/** The Google account connected to look for a vault is not wanted any more. */
function dropDrive() {
  if (!driveFresh) return;
  driveFresh = false;
  dropping = driveCall("forget").catch(() => {});
}
function findScreen() {
  dropDrive();
  const file = ["backup", t("find_file"), t("find_file_sub"), fromFile];
  setupPage({ step: 1, total: 2, back: setupScreen }, ...heading(t("find_title"), canDrive() ? "" : t("find_nodrive")),
    canDrive() ? choices(["cloud", t("gd_title"), t("find_drive_sub"), () => fromDrive()], file) : choices(file));
}
function fromFile() {
  pickFile(".json,application/json", async (file) => {
    let src;
    try { const text = await file.text(); parseBlob(text); src = backupVault(text, file.name); }
    catch (e) { return info(t("error"), errText(e, t("file_read_err"))); }
    dropDrive();
    unlockScreen(src, "unlock_file");
  });
}
async function fromDrive(other = false) {
  if (other) dropDrive();
  await dropping;
  if (!driveAccount() && !(await driveConnect())) return;
  driveFresh = true;
  setupPage({ step: 1, total: 2 }, ...heading(t("find_wait")));
  try {
    const f = await driveCall("find");
    if (!f) return noVaultScreen();
    const text = await driveCall("read", f.id);
    parseBlob(text);
    unlockScreen(backupVault(text, "Google Drive"), "unlock_drive");
  } catch (e) {
    findScreen();
    await (e instanceof DriveError ? driveError(e) : info(t("error"), errText(e, t("file_read_err"))));
  }
}
function noVaultScreen() {
  setupPage({ step: 1, total: 2, back: findScreen }, ...heading(t("none_title"), t("none_text")),
    h("div", { class: "stack" }, btn(t("none_retry"), "primary big", () => fromDrive(true)), btn(t("none_file"), "outline big", fromFile),
      btn(t("none_new"), "link", () => passwordScreen())));
}
/** The vault was found: its own password and its own Authenticator open it. */
function unlockScreen(src, where) {
  src.first = true;
  const pw = input(t("unlock_pw"), "password"), boxes = codeBoxes(() => go.click());
  const go = btn(t("unlock_go"), "primary big", () => login(false, pw, boxes.value, go, src));
  pw.addEventListener("keydown", (e) => { if (e.key === "Enter") go.click(); });
  setupPage({ step: 2, total: 2, back: findScreen }, ...heading(t("unlock_title"), t(where)),
    h("div", { class: "stack" }, withEye(pw), h("b", {}, t("unlock_code")), boxes.el, h("p", { class: "note" }, t("unlock_note")), go,
      btn(t("unlock_lost"), "link", () => helpWindow("menu", src))));
}

// -- a new vault
function passwordScreen(typed = "") {
  dropDrive();
  const total = canDrive() ? 4 : 3;
  const p1 = input(t("master_pw"), "password", { autocomplete: "new-password" });
  const p2 = input(t("repeat_pw"), "password", { autocomplete: "new-password" });
  p1.value = p2.value = typed;
  const next = () => {
    const pwd = p1.value;
    if (pwd.length < MIN_PASSWORD) return info(t("password"), t("pw_short", { n: MIN_PASSWORD }));
    if (passwordWeakness(pwd)) return info(t("password"), t("pw_weak"));
    if (pwd !== p2.value) return info(t("password"), t("pw_mismatch"));
    enroll((n, back, ...kids) => setupPage({ step: n + 1, total, back: back ?? (() => passwordScreen(pwd)) }, h("div", { class: "stack" }, ...kids)),
      async (secret, codes) => {
        try {
          opened(await Vault.create(pwd, secret, codes, store));
          navigator.storage?.persist?.();      // asks the browser not to delete the data
        } catch { return info(t("error"), t("create_failed")); }
        if (canDrive()) devicesScreen(); else lastStep();
      }, t("next"));
  };
  p1.addEventListener("keydown", (e) => { if (e.key === "Enter") p2.focus(); });
  p2.addEventListener("keydown", (e) => { if (e.key === "Enter") next(); });
  setupPage({ step: 1, total, back: setupScreen }, ...heading(t("pw_title"), t("pw_text", { n: MIN_PASSWORD })),
    h("div", { class: "stack" }, withEye(p1), withEye(p2), btn(t("next"), "primary big", next)));
}
/** The vault exists: from here nothing can be lost. */
function devicesScreen() {
  const go = btn(t("more_go"), "primary big", async () => {
    go.disabled = true;
    const ok = await driveConnect();
    go.disabled = false;
    if (!ok || !vault) return;
    sync.reset();
    toast(t("gd_connected"));
    lastStep();
  });
  setupPage({ step: 4, total: 4 }, bigIcon("cloud"), ...heading(t("more_title"), t("more_text")), h("div", { class: "stack" }, go, btn(t("later"), "link", lastStep)));
}
async function lastStep() {
  await wayIn();
  await newsQuestion();
  await endPage();
  if (vault) mainScreen();
}

/** The last question, only on a phone that has them: fingerprint or face? The Master Password was just typed: it is not asked again. */
function wayIn() {
  const kinds = bioKinds(), finger = kinds.includes("f"), face = kinds.includes("v");
  if (!vault?.dekRaw || (!finger && !face)) return Promise.resolve();
  return new Promise((done) => {
    const on = async (quick) => {
      const r = await bioAsk(quick ? "bioEnableQuick" : "bioEnable", toB64(vault.dekRaw), t("bio_title"), t(quick ? "quick_sub_enable" : "bio_sub_enable"), t("cancel"));
      if (!vault) return;                                    // locked in the meantime
      if (!r.ok) return bioError(r, quick);
      toast(t(quick ? "quick_on_toast" : "bio_on_toast"));
      done();
    };
    const useFinger = () => on(false);
    const later = () => [btn(t("way_later"), "link", () => done()), h("p", { class: "muted" }, t("way_change"))];
    const ask = () => (finger && face
      ? setupPage({}, ...heading(t("way_title"), t("way_text")),
        choices(["finger", t("way_finger"), t("way_finger_sub"), useFinger], ["glance", t("way_face"), t("way_face_sub"), warn]), ...later())
      : setupPage({}, bigIcon(finger ? "finger" : "glance"), ...heading(t(finger ? "way_finger_q" : "way_face_q"), t("way_text")),
        h("div", { class: "stack" }, btn(t(finger ? "way_finger_on" : "way_face_on"), "primary big", finger ? useFinger : warn), ...later())));
    const warn = () => setupPage({ back: ask }, bigIcon("glance"), ...heading(t("way_warn"), t("way_warn_text")),
      h("div", { class: "stack" }, btn(t("way_face_on"), "primary big", () => on(true)),
        finger ? h("div", { class: "two" }, btn(t("way_later"), "outline big", () => done()), btn(t("way_use_finger"), "outline big", useFinger)) : btn(t("way_later"), "link", () => done())));
    ask();
  });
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

// -- the recovery codes, with Copy and Print under them
function codesKit(codes) {
  const note = h("p", { class: "muted", role: "status", hidden: true });
  const say = (key) => { note.hidden = false; note.textContent = t(key); };
  const small = (icon, go) => h("button", { type: "button", class: "outline", onclick: go }, iconSpan(icon), h("span", {}, t(icon)));
  const copyBtn = small("copy", async () => { await copy(codes.join("\n"), "toast_codes", true); copyBtn.lastElementChild.textContent = t("copied"); say("copy_note"); });
  return [h("pre", { class: "codes" }, codes.join("\n")), h("div", { class: "keep" }, copyBtn, small("print", () => { say("print_note"); printCodes(codes); })), note];
}
/** On paper, without leaving a file: Android's print window, or the one of the browser. */
function printCodes(codes) {
  const title = "NSS - " + t("rc_title");
  if (native()) {
    let ok = false;
    tripOut();
    try { ok = native().print(title, codes.join("\n")); } catch { /* an Android without printing */ }
    if (!ok) info(t("print"), t("print_none"));
    return;
  }
  const paper = h("div", { class: "paper" }, h("h1", {}, title), h("pre", {}, codes.join("\n")));
  document.body.append(paper);
  addEventListener("afterprint", () => paper.remove(), { once: true });
  tripOut();
  window.print();
}

/** Two steps: the Authenticator, then the recovery codes. show(n, back, ...nodes) draws step n; back is null for the first page.
 *  On a phone the Authenticator is usually on the same screen, so NSS opens it; the QR code is for another phone.
 *  Calls onDone(secret, codes) only when the user is finished. */
function enroll(show, onDone, nextText = null) {
  const secret = newSecret(), codes = newRecoveryCodes(), uri = provisioningUri(secret);
  const phone = !!native();
  const codeForm = () => {
    const confirm = async () => {
      if (await verifyCode(secret, code.value())) stepCodes();
      else info(t("wrong_code_title"), t("wrong_code_msg"));
    };
    const code = codeBoxes(confirm);
    return [code.el, btn(nextText ?? t("confirm"), "primary big", confirm)];
  };
  const pasteKey = async () => { await copy(secret, "toast_key", true); stepCode("auth_code_key"); };

  const openAuth = async () => {
    tripOut();                               // Android shows its list of Authenticator apps
    if (native().openUri(uri)) return stepCode("auth_code_text");
    if (await confirmBox(t("link_title"), t("no_auth_app"), t("copy_key"))) await pasteKey();
  };

  const stepLink = () => (phone ? show(1, null, h("img", { class: "logo-img", src: "icons/icon-192.png", alt: "" }), ...heading(t("link_title"), t("auth_text2")),
    btn(t("auth_open"), "primary big", openAuth), btn(t("auth_other"), "link", stepScan)) : stepScan());

  const stepCode = (text) => show(1, stepLink, h("img", { class: "logo-img", src: "icons/icon-192.png", alt: "" }), ...heading(t("auth_code"), t(text)),
    ...codeForm(), btn(t("auth_again"), "link", openAuth));

  const stepScan = () => show(1, phone ? stepLink : null, ...heading(t(phone ? "auth_scan" : "link_title"), t(phone ? "auth_scan_text" : "link_text")),
    qrSvg(uri), h("p", { class: "muted" }, t("manual_key")), h("code", { class: "key", "aria-label": t("key_aria") }, secret.match(/.{4}/g).join(" ")),
    btn(t("copy_key"), "", () => copy(secret, "toast_key", true)), h("p", { class: "muted" }, t("code6_hint")), ...codeForm(),
    phone ? btn(t("auth_here"), "link", stepLink) : null);

  const stepCodes = () => {
    const done = btn(nextText ?? t("done"), "primary big", async () => { done.disabled = true; await onDone(secret, codes); done.disabled = false; }, { disabled: true });
    const saved = h("input", { type: "checkbox", id: "saved", onchange: () => { done.disabled = !saved.checked; } });
    show(2, stepLink, ...heading(t("rc_save"), t("rc_short")), ...codesKit(codes), h("label", { class: "check" }, saved, t("saved_check")), done);
  };

  stepLink();
}

// ------------------------------------------------------------------ main screen
const LOGO = /^[A-Za-z0-9+/=]+$/;
const deviceId = () => {
  let id = "";
  try { id = localStorage.getItem(DEVICE_KEY) ?? ""; } catch { /* nothing to do */ }
  if (!/^[0-9a-f]{16}$/.test(id)) {
    id = Array.from(crypto.getRandomValues(new Uint8Array(8)), (x) => x.toString(16).padStart(2, "0")).join("");
    try { localStorage.setItem(DEVICE_KEY, id); } catch { /* nothing to do */ }
  }
  return id;
};
const byId = (id) => vault?.entries.find((e) => e.id === id);
const growing = () => { try { return localStorage.getItem(GROW_KEY) !== "off"; } catch { return true; } };

/** The picture of an account: its own logo, or its pasta. */
function picture(e) {
  if (e.logo && LOGO.test(e.logo)) return h("img", { class: "pic", src: `data:image/png;base64,${e.logo}`, alt: "" });
  const svg = pastaSvg(e.pasta);
  svg.classList.add("pic");
  return svg;
}
const tint = (el, e) => { el.style.setProperty("--c", COLORS[e.color] ?? COLORS[0]); return el; };      // CSSOM, allowed by the CSP

/** The page around the screens: header, content, and the bar at the bottom. here: "pantry" or "settings". */
function page(here, ...content) {
  const tab = (name, label, art, go, on) => {
    const pill = h("span", { class: "pill" });
    pill.append(art);
    return h("button", { type: "button", class: `tab ${name}`, onclick: go, ...(on ? { "aria-current": "page" } : {}) }, pill, h("span", {}, label));
  };
  const line = (icon) => iconSpan(icon).firstElementChild;
  mount(h("div", { class: `page ${here}` },
    h("header", { class: "top" }, h("img", { src: "icons/icon-192.png", alt: "", width: 48, height: 48 }),
      h("div", {}, h("h1", {}, "NSS"), h("span", { id: "sub" })), langButton(), themeButton()),
    ...content),
  h("nav", { class: "nav" },
    tab("pantry", t("nav_pantry"), line("pantry"), () => mainScreen(true), here === "pantry"),
    tab("add", t("nav_add"), line("plus"), () => entryDialog(), false),
    tab("settings", t("settings"), ruotaSvg(), settingsScreen, here === "settings")));
  subtitle();
}
function subtitle() {
  const el = document.getElementById("sub");
  if (!el || !vault) return;
  const n = vault.entries.length, text = n === 1 ? t("count_1") : t("count_n", { n });
  el.textContent = canDrive() && driveAccount() && sync.status === "ok" ? t("sub_synced", { a: text }) : text;
}

function mainScreen(keepQuery = false) {
  if (!vault) return loginScreen();
  const from = rerender;
  rerender = pantry;
  if (!keepQuery) query = "";
  if (from !== pantry) scrollTo(0, 0);
  pantry();
  if (from === settingsScreen) slidePage(-1);
}
/** Pantry <-> Settings: the content comes a little from the side of the button that was pressed. */
function slidePage(side) {
  document.querySelectorAll(".page > :not(.top)").forEach((x) => glide(x, [{ opacity: 0, transform: `translateX(${side * 22}px)` }, { opacity: 1, transform: "none" }], 180));
  glide(document.querySelector(".tab[aria-current] .pill"), [{ transform: "scaleX(.55)" }, { transform: "none" }], 180);
}
let fresh = false;                           // fresh: just unlocked, the tiles arrive one after the other
function pantry() {
  const search = input(t("search_ph"), "search", { value: query, enterkeyhint: "search" });
  search.addEventListener("input", () => { query = search.value; refresh(200); });
  page("pantry", h("section", { id: "news", class: "news", role: "status", hidden: true }), h("section", { id: "pay", class: "news calm", hidden: true }), h("main", { id: "tiles" }),
    h("button", { type: "button", class: "ghfoot", onclick: () => openGitHub(REPO) }, iconSpan("github"), t("gh_home")));
  // the search is only a lens until it is touched; it stays open while there is something written in it
  const top = document.querySelector(".top"), wide = (on) => top.classList.toggle("searching", on);
  top.querySelector("button.lang").before(h("label", { class: "find" }, iconSpan("search"), search));
  search.addEventListener("focus", () => wide(true));
  search.addEventListener("blur", () => wide(!!search.value));
  search.addEventListener("keydown", (e) => { if (e.key === "Escape") { search.value = query = ""; search.blur(); refresh(200); } });
  wide(!!query);
  refresh();
  drawNews();
}
/** After news from Google Drive or from the autofill window. accounts: the accounts changed too. */
function redraw(accounts) {
  subtitle();
  if (rerender === pantry && accounts) refresh();
  if (rerender === settingsScreen) document.getElementById("gd")?.replaceWith(driveCard());
}

let sizes = null;                            // Map id -> size: decided when the vault opens, so tiles do not move under the finger
function ranked() {
  if (!sizes || [...sizes].some(([id, size]) => size && !byId(id))) {
    sizes = new Map(ranking(vault.entries, growing()).map(([i, size]) => [vault.entries[i].id, size]));
  }
  const place = new Map([...sizes.keys()].map((id, n) => [id, n]));
  const at = (e) => place.get(e.id) ?? place.size;
  return [...vault.entries].sort((a, b) => at(a) - at(b)).map((e) => [e, sizes.get(e.id) ?? 0]);
}
/** [column, row, height] of the n-th tile, two columns, rows in small units (the same as look.slots on the computer). */
function slot(n, grown) {
  if (!grown) return [n % 2, Math.floor(n / 2) * 5, 5];
  return [[0, 0, 8], [1, 0, 6], [1, 6, 6], [0, 8, 4]][n] ?? [n % 2, 12 + Math.floor((n - 4) / 2) * 4, 4];
}
/** Draws the accounts again. ms: the tiles that change place glide there in this time. */
function refresh(ms = 0) {
  if (!vault) return;
  subtitle();
  const box = document.getElementById("tiles");
  if (!box) return;
  const q = query.trim().toLowerCase(), extra = eggs.recipeCard(q);
  const was = new Map(ms ? [...box.querySelectorAll(".tile")].map((x) => [x.dataset.id, x.getBoundingClientRect()]) : []);
  if (!vault.entries.length && !extra) {
    return box.replaceChildren(h("div", { class: "empty" }, h("img", { class: "logo-img bob", src: "icons/icon-512.png", alt: "" }),
      h("h2", {}, t("empty_title")), h("p", { class: "muted" }, t("empty_text")), btn(t("add_first"), "primary big", () => entryDialog())));
  }
  const shown = ranked().filter(([e]) => [e.site, e.user, e.url ?? ""].some((x) => x.toLowerCase().includes(q)));
  if (!shown.length) return box.replaceChildren(extra ?? h("p", { class: "muted none" }, t("no_results")));
  const grown = !q && shown.some(([, size]) => size);
  const grid = h("div", { class: "tiles" }, ...shown.map(([e, size], n) => {
    const tile = tint(h("button", { type: "button", class: `tile s${grown ? size : 0}`, "data-id": e.id, "aria-label": `${e.site}, ${e.user}`, onclick: () => details(e.id) },
      picture(e), h("span", { class: "name" }, e.site)), e);
    const [col, row, tall] = slot(n, grown);
    tile.style.gridArea = `${row + 1} / ${col + 1} / span ${tall} / span 1`;
    return tile;
  }));
  box.replaceChildren(...(extra ? [extra] : []), grid);
  if (ms) {
    const now = [...grid.children].map((x) => [x, was.get(x.dataset.id), x.getBoundingClientRect()]);
    for (const [x, a, b] of now) {
      if (!onScreen(b)) continue;
      if (!a) glide(x, [{ opacity: 0, transform: "scale(.92)" }, { opacity: 1, transform: "none" }], ms);
      else if (a.left !== b.left || a.top !== b.top) glide(x, [{ transform: `translate(${a.left - b.left}px, ${a.top - b.top}px)` }, { transform: "none" }], ms);
    }
  } else if (fresh) {
    [...grid.children].slice(0, 12).forEach((x, n) => glide(x, [{ opacity: 0, transform: "translateY(18px) scale(.96)" }, { opacity: 1, transform: "none" }], 240, { delay: Math.min(n, 7) * 35 }));
  }
  fresh = false;
}

function useLine(e) {
  const n = uses(e), f = fills(e), a = n === 0 ? t("used_0") : n === 1 ? t("used_1") : t("used_n", { n });
  return f ? t("used_fill", { a, n: f }) : a;
}
/** A window that slides up from the bottom; a touch outside closes it. */
function bottomSheet(build) {
  return dialog((d, done) => {
    d.classList.add("bottom");
    d.addEventListener("click", (ev) => { if (ev.target === d) done(null); });
    build(d, done);
  });
}
/** The pasta flies from its tile to the window that is coming up. It needs a layer above that window: a popover. */
function flyPasta(tile, art) {
  const d = art?.closest("dialog"), from = tile?.querySelector(".pic")?.getBoundingClientRect(), pic = art?.querySelector(".pic");
  if (!d || !pic || !from?.height || !HTMLElement.prototype.showPopover || !pic.animate || reducedMotion()) return;
  const D = d.getBoundingClientRect(), P = pic.getBoundingClientRect();                 // the window is still below: where will it stop?
  const x = P.left, y = innerHeight - D.height + (P.top - D.top), k = Math.min(from.width, from.height) / P.height;
  const fly = h("div", { class: "fly", popover: "manual", "aria-hidden": "true" }, pic.cloneNode(true));
  Object.assign(fly.style, { left: `${x}px`, top: `${y}px`, width: `${P.width}px`, height: `${P.height}px`, color: getComputedStyle(art).color });
  document.body.append(fly);
  fly.showPopover();
  pic.style.visibility = "hidden";
  glide(fly, [{ transform: `translate(${from.left + (from.width - P.width * k) / 2 - x}px, ${from.top + (from.height - P.height * k) / 2 - y}px) scale(${k})` }, { transform: "none" }], 280)
    .then(() => { pic.style.visibility = ""; fly.remove(); });
}
/** "Copy password" becomes green and counts the seconds until the clipboard is cleared. */
function copiedButton(b) {
  const bar = h("i", {}), text = h("span", {}), end = copiedAt + CLIP_SECONDS * 1000, mine = b.stamp = copiedAt;
  const tick = () => {
    if (!b.isConnected || b.stamp !== mine) return;
    const left = Math.ceil((end - Date.now()) / 1000);
    if (left <= 0 || copiedAt !== mine) { b.classList.remove("copied"); return b.replaceChildren(t("sheet_pw")); }
    text.textContent = t("copied_btn", { s: left });
    setTimeout(tick, 250);
  };
  b.classList.add("copied");
  b.replaceChildren(text, bar);
  bar.style.animationDuration = `${CLIP_SECONDS}s`;
  glide(b, [{ transform: "scale(.97)" }, { transform: "scale(1.015)", offset: .6 }, { transform: "none" }], 160);
  tick();
}
async function copyPassword(id, b) {
  const e = byId(id);
  if (!e || !(await writeSecret(e.pass)) || !vault) return;
  if (b.isConnected) copiedButton(b);
  countUse(e, deviceId());
  await persist();
}

async function details(id) {
  const e = byId(id);
  if (!e) return refresh();
  const tile = [...document.querySelectorAll("#tiles .tile")].find((x) => x.dataset.id === id);
  let art = null;
  const asked = bottomSheet((d, done) => {
    const field = (label, value, ...more) => h("div", { class: "line" }, h("div", {}, h("span", { class: "lab" }, label), value), ...more);
    const small = (go) => btn("", "small", go);
    let shown = false;
    const pass = h("span", { class: "val" }, "•".repeat(10));
    const eye = setEye(small(() => {
      shown = !shown;
      pass.textContent = shown ? byId(id)?.pass ?? "" : "•".repeat(10);
      setEye(eye, shown);
    }), false);
    art = tint(h("span", { class: "art" }, picture(e)), e);
    const main = btn(t("sheet_pw"), "primary big", () => copyPassword(id, main));
    d.append(h("div", { class: "account" },
      h("div", { class: "account-top" }, art,
        h("div", {}, h("h2", {}, e.site), h("p", {}, useLine(e)), e.url ? h("p", {}, e.url) : null)),
      field(t("username"), h("span", { class: "val" }, e.user || "-"), e.user ? setIcon(small(() => done("user")), "copy", t("copy")) : null),
      field(t("password"), pass, eye),
      main,
      h("div", { class: "two" }, btn(t("aria_edit"), "big", () => done("edit")), btn(t("aria_delete"), "big remove", () => done("del"))),
      btn(t("close_btn"), "link", () => done(null))));
  });
  flyPasta(tile, art);
  const act = await asked, now = byId(id);
  if (!vault || !act || !now) return;
  if (act === "user") copy(now.user, "toast_user", false);
  else if (act === "edit") entryDialog(id);
  else if (act === "del") removeEntry(id);
}

/** Always asks first. Only then the tile leaves and the others close the space. */
async function removeEntry(id) {
  const e = byId(id);
  if (!e || !(await confirmBox(t("delete_title"), t("delete_msg", { s: e.site.length > 60 ? e.site.slice(0, 59) + "…" : e.site }), t("aria_delete"))) || !vault) return;
  const i = vault.entries.findIndex((e) => e.id === id);
  if (i < 0) return refresh();
  vault.entries.splice(i, 1);
  await persist();
  await glide([...document.querySelectorAll("#tiles .tile")].find((x) => x.dataset.id === id), [{ opacity: 1, transform: "none" }, { opacity: 0, transform: "scale(.6)" }], 120);
  refresh(220);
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

/** Adds an account, or changes the one with this id. */
function entryDialog(id = null, prefill = null) {
  const old = id === null ? prefill : byId(id);
  return bottomSheet((d, done) => {
    const labeled = (label, el) => h("label", { class: "lab" }, label, el);
    const site = input(t("site_name"), "text", { placeholder: "", value: old?.site ?? "" });
    const url = input(t("site_web"), "text", { placeholder: t("site_web_ph"), value: old?.url ?? "", inputmode: "url" });
    const user = input(t("user_email"), "text", { placeholder: "", value: old?.user ?? "", inputmode: "email" });
    const pass = input(t("password"), "password", { placeholder: "", value: old?.pass ?? "", autocomplete: "new-password" });
    const passBox = withEye(pass);
    if (!old?.pass) passBox.lastChild.click();                   // a password that is already there stays hidden; a new one is shown while it is typed
    const look = {
      logo: old?.logo ?? null,
      pasta: old?.pasta ?? leastUsed(vault.entries.map((e) => e.pasta), shownPasta()),
      color: old?.color ?? leastUsed(vault.entries.map((e) => e.color), shownColors()),
    };
    const art = tint(h("span", { class: "art" }), look), what = h("h3", {}), drop = btn(t("logo_drop"), "small", () => { look.logo = null; draw(); });
    const wanted = shownPasta(), offered = ALL_PASTA.filter((p) => wanted.includes(p) || p === look.pasta);
    const shape = (p) => { const name = ALL_PASTA_NAMES[ALL_PASTA.indexOf(p)];
      return h("button", { type: "button", class: "shape", "data-pasta": p, "aria-label": name, title: name,
        onclick: () => { look.pasta = p; look.logo = null; draw(); } }, pastaSvg(p)); };
    const shapes = offered.map(shape);
    // the star that is not there yet: it comes with a star on GitHub
    const locked = found("stellina") || look.pasta === "stellina" ? null : h("button", { type: "button", class: "shape locked", "aria-label": t("star_title"), title: t("star_title"),
      onclick: async () => { if (await starDialog()) { const x = shape("stellina"); locked.replaceWith(x); shapes.push(x); look.pasta = "stellina"; look.logo = null; draw(); } } },
      pastaSvg("stellina"), h("b", { "aria-hidden": "true" }, "?"));
    const hues = shownColors(), inks = COLORS.map((_, i) => i).filter((i) => hues.includes(i) || i === look.color);
    const colors = inks.map((i) => tint(h("button", { type: "button", class: "color", "aria-label": t("col_" + i), title: t("col_" + i),
      onclick: () => { look.color = i; draw(); } }), { color: i }));
    const box = tint(h("div", { class: "account" }), look);
    const strip = h("div", { class: "shapes strip" }, ...shapes, ...(locked ? [locked] : []));
    strip.addEventListener("wheel", (e) => { if (Math.abs(e.deltaY) > Math.abs(e.deltaX)) { strip.scrollLeft += e.deltaY; e.preventDefault(); } }, { passive: false });
    const die = setIcon(h("button", { type: "button", class: "die", onclick: () => { pass.value = generatePassword(); } }), "dice", t("generate"));
    const draw = () => {
      art.replaceChildren(picture(look));
      tint(art, look); tint(box, look);
      what.textContent = look.logo ? t("logo_ok") : ALL_PASTA_NAMES[ALL_PASTA.indexOf(look.pasta)];      // only the name of the chosen shape
      drop.hidden = !look.logo;
      shapes.forEach((x) => x.setAttribute("aria-pressed", String(!look.logo && x.dataset.pasta === look.pasta)));
      colors.forEach((x, n) => x.setAttribute("aria-pressed", String(inks[n] === look.color)));
    };
    const save = btn(t("save"), "primary big", async () => {
      if (!site.value.trim()) return info(t("missing_title"), t("missing_msg"));
      const before = id === null ? {} : byId(id) ?? old;       // keeps what this window does not know, so editing never loses data
      const entry = { ...before, site: site.value.trim(), user: user.value, pass: pass.value, url: normHost(url.value), ...look };
      if (!entry.url) delete entry.url;
      const i = id === null ? -1 : vault.entries.findIndex((e) => e.id === id);
      if (i < 0) vault.entries.push(entry); else vault.entries[i] = entry;
      save.disabled = true;
      if (await persist()) { refresh(); done(true); } else save.disabled = false;
    });
    box.append(
      h("div", { class: "account-top" }, art, h("div", {}, h("h2", {}, t(id === null ? "dlg_title" : "dlg_edit")))),
      labeled(t("site_name"), site), labeled(t("site_web"), url), labeled(t("user_email"), user), h("div", { class: "lab" }, t("password"), h("div", { class: "with-die" }, passBox, die)),
      what, strip,
      h("h3", {}, t("color_title")), h("div", { class: "colors" }, ...colors),
      h("div", { class: "two" }, btn(t("load_icon"), "", () => pickFile("image/*", async (file) => {
        try { look.logo = await thumbnail(file); draw(); } catch { info(t("error"), t("bad_image")); }
      })), drop),
      h("div", { class: "two end" }, btn(t("cancel"), "big", () => done(false)), save));
    draw();
    d.append(box);
    requestAnimationFrame(() => { const on = strip.querySelector('[aria-pressed="true"]'); if (on) strip.scrollLeft = on.offsetLeft - strip.offsetLeft - strip.clientWidth / 2; });
  });
}

// ------------------------------------------------------------------ autofill (Android app only)
// Android's autofill service (in the app) knows the website and asks us to unlock; the vault never leaves this page
// except for the single login the user picks here.
const autofillCtx = () => { try { const s = native()?.autofillContext?.(); return s ? JSON.parse(s) : null; } catch { return null; } };

async function afterLogin() {
  const ctx = autofillCtx();
  if (ctx?.mode === "fill" && ctx.domain) return fillScreen(normHost(ctx.domain));
  if (overlay()) { rerender = null; mount(); } else mainScreen();         // saving a login: the website stays there too
  await offerPendingSave(ctx?.mode === "save");
}

/** NSS was opened by a website: it is only a sheet at the bottom, and the website stays visible behind it (AutofillActivity is see-through). */
const overlay = () => !!load() && !!autofillCtx()?.mode;
const leaveOverlay = () => { try { native()?.finishAutofill?.(); } catch { /* nothing to do */ } };
const overHead = (title, sub) => h("div", { class: "over-head" }, h("img", { src: "icons/icon-192.png", alt: "" }), h("div", {}, h("h2", {}, title), h("p", {}, sub)));

/** A login the phone saw being typed on a website: one tap stores it (or updates the password of the same login). */
async function offerPendingSave(closeAfter) {
  const p = saveDraft ?? pendingLogin();
  saveDraft = null;
  const finish = async (saved = false) => {
    try { native()?.clearPendingSave?.(); } catch { /* nothing to do */ }
    if (saved && closeAfter && driveAccount()) {             // this window is about to close: first the other devices get the login
      sync.syncNow();
      for (let i = 0; i < 40 && vault && (sync.now || sync.busy) && !["offline", "auth", "server", "other_vault"].includes(sync.status); i++) await pause(150);
    }
    if (saved && closeAfter) await pause(1100);              // time to read "Login saved"
    if (closeAfter) try { native()?.finishAutofill?.(); } catch { /* nothing to do */ }
  };
  const domain = normHost(p?.domain);
  if (!p || !domain || !vault) return finish();
  p.user = cleanUser(p.user);
  const look = () => findLogin(vault?.entries ?? [], domain, p.user, p.pass), known = look();
  let saved = false;
  if (known.state !== "new") {
    if (known.state === "changed" && await confirmBox(t("update_offer_title"), t("update_offer_text", { u: known.entry.user || "-", d: domain }), t("update_yes"))) {
      const { entry } = look();                              // looked up again: a sync may have changed the list meanwhile
      if (entry) { entry.pass = p.pass; saved = await persist(); }
      if (saved) { refresh(); toast(t("toast_updated")); }
    }
    return finish(saved);
  }
  const choice = closeAfter ? "save" : await dialog((d, done) => d.append(sheet(        // closeAfter: confirmed a moment ago on the card
    h("h2", {}, t("save_offer_title")), h("p", {}, t("save_offer_text", { d: domain, u: p.user || "-" })),
    btn(t("save_yes"), "primary big", () => done("save")), btn(t("save_edit"), "outline big", () => done("edit")),
    btn(t("dont_save"), "link", () => done(null)))));
  const entry = { site: suggestName(domain) || domain, url: domain, user: p.user, pass: p.pass, logo: null };
  if (choice === "save") {
    vault.entries.push(entry);
    saved = await persist();
    if (saved) { refresh(); toast(t("toast_saved_login")); }
  } else if (choice === "edit") saved = !!(await entryDialog(null, entry));
  await finish(saved);
}

/** A website asked for a login: a sheet over it lists only the accounts of that site. */
function fillScreen(domain) {
  rerender = null;
  let showAll = false;
  /** Hands the login to the website, and counts it. The app closes this window at once: so the count is saved before. */
  const give = async (e) => {
    const was = structuredClone(e.use ?? {});
    countUse(e, deviceId(), true);
    try { await vault.save(); } catch { /* not counted, but still filled in */ }
    let ok = false;
    try { ok = !!native()?.autofillPick?.(e.user, e.pass); } catch { ok = false; }
    if (!ok) { e.use = was; await persist(); }
    return ok;
  };
  const pick = async (e) => {
    if (!siteMatches(e.url, domain) && !(await confirmBox(t("fill_title"), t("fill_warn", { d: domain }), t("fill_anyway")))) return;
    if (!(await give(e))) info(t("error"), t("fill_fail"));
  };
  const draw = () => {
    if (!vault) return;
    const list = ranked().map(([e]) => e).filter((e) => showAll || siteMatches(e.url, domain));
    const rows = list.map((e) => h("button", { type: "button", class: "fillrow", onclick: () => pick(e) },
      tint(h("span", { class: "art" }, picture(e)), e), h("span", { class: "who" }, h("b", {}, e.site), h("span", {}, e.user)), h("span", { class: "go" }, t("fill_go"))));
    mount(h("div", { class: "center login" },
      overHead(t("fill_title"), list.length ? t("fill_for", { d: domain }) : t("fill_none", { d: domain })),
      h("div", { class: "stack" }, ...rows,
        !list.length && !showAll ? btn(t("fill_all"), "", () => { showAll = true; draw(); }) : null,
        btn(t("fill_add"), "", async () => { await entryDialog(null, { site: suggestName(domain), url: domain }); draw(); }),
        btn(t("cancel"), "link", leaveOverlay))));
  };
  const matches = vault.entries.filter((e) => siteMatches(e.url, domain));
  if (matches.length === 1) {                // only one login for this site: fill it right away
    mount();
    give(matches[0]).then((ok) => { if (!ok) draw(); });
    return;
  }
  draw();
}

// ------------------------------------------------------------------ settings (a page, like Android's Settings)
/** Android-style list of choices (radio buttons). Resolves with the chosen value, or null. */
function choose(title, options, current) {
  return dialog((d, done) => d.append(sheet(h("h2", {}, title),
    h("div", { class: "radios", role: "radiogroup" }, ...options.map(([value, label]) =>
      h("button", { type: "button", class: "radio-row", role: "radio", "aria-checked": String(value === current), onclick: () => done(value) },
        h("span", { class: "radio" }), h("span", {}, label)))),
    btn(t("cancel"), "link", () => done(null)))));
}


/** trailing: "chev" (opens something), "" (does it at once) or true / false for a switch. */
function settingRow(icon, title, sub, onclick, trailing = "chev", cls = "") {
  const tail = trailing === "" ? null : trailing === "chev" ? h("span", { class: "st-chev", "aria-hidden": "true" }, "›")
    : h("span", { class: `switch${trailing ? " on" : ""}`, role: "switch", "aria-checked": String(!!trailing) });
  return h("button", { type: "button", class: `st-row ${cls}`.trim(), onclick },
    iconSpan(icon),
    h("span", { class: "st-text" }, h("span", { class: "st-title" }, title), sub ? h("span", { class: "st-sub" }, sub) : null), tail);
}

/** Google Drive: what is going on, and what can be done about it. */
function driveCard() {
  const card = h("section", { class: "gd", id: "gd" });
  const head = (sub) => h("div", { class: "gd-head" }, iconSpan("cloud"), h("div", {}, h("h3", {}, t("gd_title")), h("p", {}, sub)));
  const who = driveAccount();
  if (!who) { card.append(head(t("gd_text")), btn(t("gd_connect"), "primary big", driveOn)); return card; }
  const min = Math.floor((Date.now() - sync.lastOk) / 60000), st = sync.status;
  const text = st === "ok" ? (min < 1 ? t("gd_ok") : t("gd_ok_min", { n: min })) : t({ offline: "gd_offline", server: "gd_server", auth: "gd_auth", other_vault: "gd_other" }[st] ?? "gd_working");
  const act = st === "auth" ? btn(t("gd_reconnect"), "primary big", driveOn) : st === "other_vault" ? btn(t("gd_open"), "primary big", driveJoin) : null;
  card.append(head(who), h("p", { class: ["auth", "other_vault"].includes(st) ? "warn" : "", role: "status" }, text), act ?? "",
    settingRow("refresh", t("gd_auto"), t("gd_auto_sub"), () => {
      try { if (driveAuto()) localStorage.setItem(AUTO_KEY, "off"); else localStorage.removeItem(AUTO_KEY); } catch { /* nothing to do */ }
      sync.soon();
      redraw(false);
    }, driveAuto()),
    h("div", { class: "two" }, btn(t("gd_now"), "big", () => sync.syncNow(), { disabled: !!act }), btn(t("gd_disconnect"), "big", driveOff)));
  return card;
}

const autofillStatus = () => { try { return native()?.autofillStatus?.() ?? "unsupported"; } catch { return "unsupported"; } };
const browsers = () => { try { return JSON.parse(native()?.browsers?.() ?? "[]"); } catch { return []; } };

/** Choose a browser, read what to do there, and go to its settings. */
async function pickBrowser() {
  const list = browsers();
  const label = (b) => h("span", { class: "br-name" }, b.icon ? h("img", { src: b.icon, alt: "", width: 32, height: 32 }) : null, b.name);
  const id = await choose(t("br_pick"), list.map((b) => [b.id, label(b)]), null);
  const b = list.find((x) => x.id === id);
  if (!b || !(await confirmBox(b.name, t({ on: "br_text_on", off: "br_text_off" }[b.nss] ?? "br_text_other"), t("br_open", { name: b.name })))) return;
  tripOut();
  try { native().openBrowser(b.id); } catch { /* nothing to do */ }
}
let afAsked = false;                                         // the person has just gone to Android to choose NSS

/** On or off, Android's own screen opens: the choice is made there. Back in NSS the row says how it went. */
function autofillSwitch() {
  afAsked = true;
  tripOut();
  try { native().openAutofillSettings(); } catch { afAsked = false; }
}

/** Called by the Android app every time it comes back to the front. */
window.nssResumed = async () => {
  if (!vault || rerender !== settingsScreen) { afAsked = false; return; }
  const asked = afAsked;
  afAsked = false;
  if (!document.querySelector("dialog[open]")) settingsScreen();
  if (!asked) return;
  const on = autofillStatus() === "on";                      // a browser may have a switch of its own: it follows
  if (browsers().some((b) => b.nss === (on ? "off" : "on")) && await confirmBox(t(on ? "br_next" : "br_back"), t(on ? "br_next_text" : "br_back_text"), t("br_pick"))) await pickBrowser();
};

/** A page one step inside Settings, so that the first page stays short. */
function subPage(here, title, rows) {
  if (!vault) return loginScreen();
  const first = rerender !== here;
  rerender = here;
  page("settings", h("main", { class: "prefs" }, btn("‹ " + t("back"), "link st-back", settingsScreen), h("section", { class: "st-sec" }, h("h3", {}, title), ...rows)));
  if (first) scrollTo(0, 0);
}
// ------------------------------------------------------------------ Personalization: which shapes and colors are offered
const hidden = (key) => { try { const v = JSON.parse(localStorage.getItem(key) ?? "[]"); return Array.isArray(v) ? v : []; } catch { return []; } };
const ownPasta = () => ALL_PASTA.filter((p) => PASTA.includes(p) || found(p));          // all the ones this phone has
const allColors = () => COLORS.map((_, i) => i);
const shownOf = (all, key) => { const off = hidden(key), on = all.filter((x) => !off.includes(x)); return on.length ? on : all; };
const shownPasta = () => shownOf(ownPasta(), HIDE_PASTA);
const shownColors = () => shownOf(allColors(), HIDE_COLOR);
/** The list of one of the two, each with its name and its switch. At least one stays on. */
function pickList(title, all, key, picture, name) {
  return bottomSheet((d, done) => {
    const box = h("div", { class: "sheet picklist" }), say = h("p", { class: "pick-say", role: "status" });
    const keep = (off) => { try { localStorage.setItem(key, JSON.stringify(off)); } catch { /* for this time only */ } };
    const draw = () => {
      const on = shownOf(all(), key);
      box.replaceChildren(h("div", { class: "pick-head" }, h("h2", {}, title), h("span", {}, t("n_of", { n: on.length, m: all().length })),
        btn(t("all"), "link", () => { keep([]); say.textContent = ""; draw(); })),
        ...all().map((x) => h("button", { type: "button", class: "pick-row", role: "switch", "aria-checked": String(on.includes(x)), onclick: () => {
          if (on.length === 1 && on[0] === x) { say.textContent = t("min_one"); return; }
          say.textContent = "";
          keep(on.includes(x) ? [...hidden(key), x] : hidden(key).filter((y) => y !== x));
          const at = d.scrollTop; draw(); d.scrollTop = at;
        } }, picture(x), h("span", { class: "pick-name" }, name(x)), h("span", { class: `switch${on.includes(x) ? " on" : ""}`, "aria-hidden": "true" }))),
        say, btn(t("done"), "primary big", () => done()));
    };
    draw();
    d.append(box);
  });
}
const pickSettings = () => {
  const count = (on, all) => t("n_of", { n: on.length, m: all.length });
  subPage(pickSettings, t("st_pick"), [
    settingRow("shape", t("pasta_title"), count(shownPasta(), ownPasta()), async () => {
      await pickList(t("pasta_title"), ownPasta, HIDE_PASTA, (p) => tint(h("span", { class: "pick-pic" }, pastaSvg(p)), { color: 0 }), (p) => ALL_PASTA_NAMES[ALL_PASTA.indexOf(p)]);
      if (vault) pickSettings();
    }),
    settingRow("palette", t("color_title"), count(shownColors(), allColors()), async () => {
      await pickList(t("color_title"), allColors, HIDE_COLOR, (i) => tint(h("span", { class: "pick-dot" }), { color: i }), (i) => t("col_" + i));
      if (vault) pickSettings();
    }),
  ]);
};
const dataSettings = () => subPage(dataSettings, t("sec_data"), [
  settingRow("export", t("st_export"), t("st_export_sub"), exportVault),
  settingRow("import", t("st_import"), t("st_import_sub"), () => helpWindow("restore")),
]);
const resetPage = () => subPage(resetPage, t("sec_reset"), [
  settingRow("reset", t("st_reset_set"), t("st_reset_set_sub"), resetSettings),
  settingRow("wipe", t("st_wipe"), t("st_wipe_sub"), wipeAll, "chev", "remove"),
]);

function settingsScreen() {
  if (!vault) return loginScreen();
  const first = rerender !== settingsScreen, before = rerender;
  rerender = settingsScreen;
  const later = (fn) => async () => { await fn(); if (vault && rerender === settingsScreen) settingsScreen(); };          // redrawn after a change
  const bio = bioStatus(), quick = quickStatus(), af = autofillStatus();
  const security = [
    settingRow("lock", t("lock_now"), t("lock_now_sub"), lock, ""),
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
    af === "on" || af === "off" ? [t("sec_autofill"), [settingRow("autofill", t("st_af"), t(af === "on" ? "st_af_on" : "st_af_off"), later(autofillSwitch), af === "on"),
      browsers().length ? settingRow("browser", t("st_browser"), t("st_browser_sub"), later(pickBrowser)) : null]] : null,
    [t("sec_look"), [
      settingRow("language", t("st_lang"), LANGS[getLang()], later(async () => {
        const v = await choose(t("st_lang"), Object.entries(LANGS), getLang());
        if (v) changeLanguage(v);
      })),
      settingRow("grow", t("st_grow"), t("st_grow_sub"), later(() => {
        try { if (growing()) localStorage.setItem(GROW_KEY, "off"); else localStorage.removeItem(GROW_KEY); } catch { /* nothing to do */ }
        sizes = null;
      }), growing()),
      settingRow("pencil", t("st_pick"), t("st_pick_sub"), pickSettings),
    ]],
    canNews() ? [t("sec_news"), [
      settingRow("bell", t("st_news"), t(kept(NEWS_KEY) === "on" ? "st_news_on" : "st_news_off"), later(() => {
        keep(NEWS_KEY, kept(NEWS_KEY) === "on" ? "off" : "on");
        newsHidden = false;
        newsCheck();
      }), kept(NEWS_KEY) === "on"),
      settingRow("refresh", t("st_news_now"), t("st_news_have", { v: APP_VERSION }), () => newsCheck(true)),
    ]] : null,
    ["", [
      settingRow("export", t("sec_data"), t("st_data_sub"), dataSettings),
      settingRow("reset", t("sec_reset"), t("st_reset_sub"), resetPage),
    ]],
  ].filter(Boolean);
  page("settings", h("main", { class: "prefs" }, canDrive() ? driveCard() : null,
    ...sections.map(([title, rows]) => h("section", { class: "st-sec" }, title ? h("h3", {}, title) : null, ...rows.filter(Boolean))),
    canPay() ? h("section", { class: "st-sec" }, h("h3", {}, t("pay_section")), h("div", { class: "pay-card" }, h("p", {}, t("pay_free")), payButton()),
      CODE_KEY && !found("medaglione") ? btn(t("code_btn"), "link", async () => { if (await codeDialog()) settingsScreen(); }) : null) : null,
    h("p", { class: "st-foot", onclick: versionTap }, `NSS · Nonna's Secret Sauce · ${APP_VERSION}`)));
  if (first) scrollTo(0, 0);
  if (before === pantry) slidePage(1);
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

const SETTING_KEYS = [LOCK_KEY, LEAVE_KEY, GROW_KEY, HIDE_PASTA, HIDE_COLOR, AUTO_KEY, NEWS_KEY, NEWS_AT, NEWS_TAG, "dnm_lang"];
async function resetSettings() {
  if (!(await confirmBox(t("st_reset_set"), t("reset_set_confirm"), t("reset_btn")))) return;
  for (const k of SETTING_KEYS) { try { localStorage.removeItem(k); } catch { /* nothing to do */ } }
  try { native()?.bioDisable?.(); } catch { /* nothing to do */ }
  initLang();
  sizes = null;
  closeDialogs();
  settingsScreen();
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
  if (canDrive()) driveCall("forget").catch(() => {});       // the Google account, on this phone only
  if (vault) vault._save = async () => {};                   // a save that is still under way must not bring the file back
  try { localStorage.clear(); } catch { /* nothing to do */ }
  try { sessionStorage.clear(); } catch { /* nothing to do */ }
  vault = null;
  wipeClip();
  document.querySelectorAll("dialog").forEach((x) => x.close());
  initLang();
  await info(t("st_wipe"), t("wipe_done"));
  setupScreen();
}

async function securityReset() {
  if (!(await confirmBox(t("sec_title"), t("sec_confirm"), t("continue_btn")))) return;
  await dialog((d, done) => {
    const box = h("div", { class: "sheet" });
    d.append(box);
    enroll((_n, _back, ...kids) => box.replaceChildren(h("div", { class: "stack" }, ...kids)), async (secret, codes) => {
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
if (overlay()) {
  document.documentElement.classList.add("over");
  document.addEventListener("click", (e) => { if ([...document.querySelectorAll("#app input")].some((x) => x.value)) return;      // something is already typed: only Cancel or Back
    if (e.target === document.documentElement || e.target === document.body || e.target.id === "app") leaveOverlay();   // a tap on the website
  });
}
if (load()) loginScreen(); else setupScreen();
for (const ev of ["pointerdown", "pointermove", "keydown", "touchstart", "scroll", "wheel"]) {
  addEventListener(ev, () => { lastActivity = Date.now(); }, { passive: true, capture: true });
}
setInterval(checkIdle, 250);
setInterval(() => { sync.tick(); if (rerender === settingsScreen && !document.querySelector("dialog[open]") && Date.now() - cardAt > 30000) { cardAt = Date.now(); redraw(false); } }, 400);
document.addEventListener("visibilitychange", () => { if (!document.hidden) checkIdle(); });
