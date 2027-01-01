// The suggestions under a login box. This window belongs to the extension: the page around it cannot read it or click it.
// A page could still try to trick you into clicking it (covering it, making it transparent, putting it under the mouse at the
// last moment). So a click counts only if the browser confirms that this window has been fully visible, with nothing on top
// and no effects applied, for at least half a second.
import { accountButton, el, errorText, send, t } from "./ui.js";

const main = document.getElementById("main");
const STEADY = 500;
let visibleSince = 0;
new IntersectionObserver((list) => {
  const e = list[list.length - 1];
  const seen = e.isVisible === true && e.intersectionRatio >= 0.98;
  if (!seen) visibleSince = 0; else visibleSince ||= performance.now();
}, { threshold: [0, 0.5, 0.98, 1], trackVisibility: true, delay: 100 }).observe(main);
function genuine(e) {
  if (!e.isTrusted) return false;
  if (visibleSince > 0 && performance.now() - visibleSince >= STEADY) return true;
  if (!main.querySelector(".again")) {                              // say why nothing happened, instead of looking broken
    main.querySelector("header").after(el("p", t("again"), { className: "err again" }));
    send({ op: "size", height: Math.ceil(main.getBoundingClientRect().height) + 2 });
  }
  return false;
}

function show(...nodes) {
  const x = el("button", "×", { className: "x", type: "button", title: t("hide"), ariaLabel: t("hide") });
  x.onclick = () => send({ op: "close", height: -1 });
  const head = el("header");
  head.append(el("img", "", { src: "icons/32.png", alt: "", width: 18, height: 18 }), el("span", "NSS"), x);
  main.replaceChildren(head, ...nodes);
  send({ op: "size", height: Math.ceil(main.getBoundingClientRect().height) + 2 });
}
const failed = (error) => show(el("p", errorText(error)));

const icon = (d) => {
  const s = document.createElementNS("http://www.w3.org/2000/svg", "svg");
  s.setAttribute("viewBox", "0 0 24 24");
  for (const one of d) { const p = document.createElementNS(s.namespaceURI, "path"); p.setAttribute("d", one); s.append(p); }
  return s;
};
const EYE = ["M2.5 12S6 5.5 12 5.5 21.5 12 21.5 12 18 18.5 12 18.5 2.5 12 2.5 12Z", "M12 9a3 3 0 1 0 0 6 3 3 0 0 0 0-6Z"];
const EYE_OFF = ["M9.9 5.7A9 9 0 0 1 12 5.5C18 5.5 21.5 12 21.5 12A16 16 0 0 1 18.8 15.4M6.3 7.3A15.5 15.5 0 0 0 2.5 12S6 18.5 12 18.5A9 9 0 0 0 16.6 17.2M9.9 9.9A3 3 0 0 0 14.1 14.1M4 4L20 20"];
const PENCIL = ["M4 20l1-4.5L16 4.5a2 2 0 0 1 3 0l.5.5a2 2 0 0 1 0 3L8.5 19 4 20ZM14.5 6l3.5 3.5"];

/** One line of the card: its name, a box and the button on its right. */
function line(label, box, d, name, onclick) {
  const b = el("button", "", { type: "button", className: "tool", title: name, ariaLabel: name, onclick });
  const words = el("label"), row = el("div", "", { className: "line" });
  b.append(icon(d));
  words.append(el("small", label), box);
  row.append(words, b);
  return row;
}

/** The card after a login that worked. The password is only dots: it is asked for when the eye is clicked. */
async function save() {
  let p = await send({ op: "pending" });
  if (!p.ok) return send({ op: "close" });
  const DOTS = "\u2022".repeat(12);
  const user = el("input", "", { type: "text", value: p.user, placeholder: t("no_user"), readOnly: true, spellcheck: false, autocomplete: "off", maxLength: 300 });
  const pass = el("input", "", { type: "text", value: DOTS, readOnly: true, autocomplete: "off" });
  const userLine = line(t("user_name"), user, PENCIL, t("edit_user"), (e) => { if (!genuine(e)) return; user.readOnly = false; user.focus(); user.select(); });
  const passLine = line(t("password"), pass, EYE, t("show_password"), async (e) => {
    if (!genuine(e)) return;
    const b = e.currentTarget, hidden = pass.value === DOTS && !pass.dataset.shown;
    if (hidden) { const r = await send({ op: "reveal" }); if (!r.ok) return; pass.value = r.pass; pass.dataset.shown = "1"; }
    else { pass.value = DOTS; delete pass.dataset.shown; }
    b.replaceChildren(icon(hidden ? EYE_OFF : EYE));
    b.title = b.ariaLabel = t(hidden ? "hide_password" : "show_password");
  });
  const yes = el("button", "", { className: "main", type: "button" }), no = el("button", t("dont_save"), { className: "quiet", type: "button" });
  const buttons = el("div", "", { className: "row two" });
  buttons.append(no, yes);
  const ready = (error) => {
    const changed = p.state === "changed";
    yes.textContent = t(changed ? "update" : "save");
    yes.disabled = no.disabled = false;
    show(...(changed ? [el("p", t("update_question", p.host))] : []), userLine, passLine, ...(error ? [el("p", error, { className: "err" })] : []), buttons);
    main.querySelector("header").classList.add("big");
    main.querySelector("header img").width = main.querySelector("header img").height = 36;
    const title = el("div");
    title.append(el("h1", t(changed ? "update_title" : "save_title")), el("p", p.host));
    main.querySelector("header span").replaceWith(title);
    send({ op: "size", height: Math.ceil(main.getBoundingClientRect().height) + 2 });
  };
  no.onclick = async (e) => { if (!e.isTrusted) return; await send({ op: "refuse" }); send({ op: "close" }); };
  yes.onclick = async (e) => {
    if (!genuine(e)) return;
    yes.disabled = no.disabled = true;
    user.readOnly = true;
    const out = await send({ op: "save", user: user.value, update: p.state === "changed" });
    if (out.error === "changed") { p = { ...p, state: "changed" }; return ready(); }
    if (!out.ok) return ready(out.error === "locked" ? t("save_locked") : errorText(out.error));
    show(el("p", t("saved")));
    setTimeout(() => send({ op: "close" }), 1600);
  };
  ready();
}

const r = location.hash === "#save" ? (await save(), null) : await send({ op: "list" });
if (!r) { /* the save question is on screen */ } else if (r.ok && r.accounts.length) {
  const buttons = r.accounts.map((a) => accountButton(a, async (e) => {
    if (!genuine(e)) return;
    buttons.forEach((b) => { b.disabled = true; });
    const out = await send({ op: "fill", ref: a.ref });
    if (!out.ok) failed(out.error);
  }));
  const box = el("div", "", { className: "accounts" });
  box.append(...buttons);
  show(box);
  addEventListener("focus", () => buttons[0].focus());
  addEventListener("keydown", (e) => {
    const i = buttons.indexOf(document.activeElement);
    if (e.key === "ArrowDown") buttons[Math.min(i + 1, buttons.length - 1)].focus();
    else if (e.key === "ArrowUp") buttons[Math.max(i - 1, 0)].focus();
    else if (e.key === "Escape") send({ op: "close" });
    else return;
    e.preventDefault();
  });
} else if (r.error === "locked") {
  const b = el("button", t("unlock"), { className: "main", type: "button" });
  b.onclick = async (e) => { if (!genuine(e)) return; await send({ op: "show" }); send({ op: "close" }); };
  show(el("p", t("locked_short")), b);
  addEventListener("focus", () => b.focus());
} else if (r.ok) send({ op: "close" });
else failed(r.error);
