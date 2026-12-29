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

async function save() {
  const p = await send({ op: "pending" });
  if (!p.ok) return send({ op: "close" });
  const yes = el("button", t("save"), { className: "main", type: "button" }), no = el("button", t("dont_save"), { className: "quiet", type: "button" });
  const ready = (error) => {
    const text = el("p", t(p.state === "changed" ? "update_question" : "save_question", p.host));
    const buttons = el("div", "", { className: "row" });
    buttons.append(no, yes);
    yes.disabled = no.disabled = false;
    show(el("h1", t(p.state === "changed" ? "update_title" : "save_title")), text, el("p", p.user || t("no_user"), { className: "user" }),
      ...(error ? [el("p", error, { className: "err" })] : []), buttons);
  };
  no.onclick = async (e) => { if (!e.isTrusted) return; await send({ op: "refuse" }); send({ op: "close" }); };
  yes.onclick = async (e) => {
    if (!genuine(e)) return;
    yes.disabled = no.disabled = true;
    const out = await send({ op: "save" });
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
