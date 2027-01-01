import { pastaSvg } from "./pasta.js";

// Small helpers shared by the popup and the suggestions. Text is always set as text: names are never read as HTML.
// The words are those of the language chosen in NSS; until NSS has said it, those of the browser.
const lang = (await chrome.storage.local.get("lang")).lang;
const words = ["en", "it"].includes(lang) ? await fetch(chrome.runtime.getURL(`_locales/${lang}/messages.json`)).then((r) => r.json()).catch(() => null) : null;
export const t = (key, arg) => (words?.[key] ? words[key].message.replace("$1", () => arg ?? "") : chrome.i18n.getMessage(key, arg)) || key;
export const send = (msg) => chrome.runtime.sendMessage(msg).then((r) => r ?? { ok: false, error: "unexpected" }, () => ({ ok: false, error: "unexpected" }));
export function el(tag, text, props = {}) {
  const e = Object.assign(document.createElement(tag), props);
  if (text) e.textContent = text;
  return e;
}

const KNOWN = ["no_host", "not_running", "busy", "save_failed", "not_found", "no_fields", "moved", "blocked_page", "only_https", "locked"];
export const errorText = (error) => t(KNOWN.includes(error) ? error : "unexpected");

// Light or dark as NSS: asked again twice a second while the window is open, so it changes as soon as the button is pressed in NSS.
const paint = (theme) => document.documentElement.classList.toggle("light", theme === "light");
async function followTheme() {
  const r = await send({ op: "theme" });
  if (r.ok) paint(r.theme);
  if (r.ok && r.lang && r.lang !== lang) return location.reload();          // the language was changed in NSS
  setTimeout(followTheme, 500);
}
chrome.storage.local.get("theme").then((r) => { paint(r.theme); followTheme(); }, followTheme);

// The colors of the accounts, in the order of NSS (COLORS in sync.py).
const COLORS = ["#E0452E", "#8A6BB8", "#7DB046", "#F09A2E", "#C43A60", "#EBC23C", "#3F9A68", "#F0A89C",
  "#4C7FC0", "#6DB9D8", "#2F9A92", "#DD7FA6", "#A9539B", "#9C6644", "#9B9A92", "#EFE4CE"];

/** An account: its pasta, its names and "Fill in". large: the first one of the popup. */
export function accountButton(a, onclick, large = false) {
  const b = el("button", "", { className: large ? "account large" : "account", type: "button" });
  b.style.setProperty("--c", COLORS[a.color] ?? COLORS[0]);
  const art = el("span", "", { className: "art" }), who = el("span", "", { className: "who" });
  art.append(pastaSvg(a.pasta));
  who.append(...(large ? [el("span", t("for_site"))] : []), el("b", a.site), el("span", a.user));
  b.append(art, who, el("span", t("fill"), { className: "go" }));
  b.onclick = onclick;
  return b;
}
