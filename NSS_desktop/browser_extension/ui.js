// Small helpers shared by the popup and the suggestions. Text is always set as text: names are never read as HTML.
export const t = (key, arg) => chrome.i18n.getMessage(key, arg) || key;
export const send = (msg) => chrome.runtime.sendMessage(msg).then((r) => r ?? { ok: false, error: "unexpected" }, () => ({ ok: false, error: "unexpected" }));
export function el(tag, text, props = {}) {
  const e = Object.assign(document.createElement(tag), props);
  if (text) e.textContent = text;
  return e;
}

// The colors: the theme chosen in NSS, remembered for when NSS is closed. A name style.css does not know leaves the black one.
const paint = (name) => { if (typeof name === "string") document.documentElement.dataset.theme = name; };
chrome.storage.local.get("theme").then((s) => paint(s.theme), () => {});
chrome.storage.onChanged.addListener((c, area) => { if (area === "local" && c.theme) paint(c.theme.newValue); });

const KNOWN = ["no_host", "not_running", "busy", "save_failed", "not_found", "no_fields", "moved", "blocked_page", "only_https", "locked"];
export const errorText = (error) => t(KNOWN.includes(error) ? error : "unexpected");

export function accountButton(a, onclick) {
  const b = el("button", "", { className: "account", type: "button" });
  b.append(el("span", [...a.site].find((c) => /[\p{L}\p{N}]/u.test(c))?.toUpperCase() ?? "?", { className: "label", ariaHidden: "true" }));
  const text = el("span", "", { className: "who" });
  text.append(el("b", a.user || a.site), el("span", a.site));
  b.append(text);
  b.onclick = onclick;
  return b;
}
