// The window behind the NSS button of the browser: connects the browser the first time, then shows this website's accounts.
import { ruotaSvg } from "./pasta.js";
import { accountButton, el, errorText, send, t } from "./ui.js";

const main = document.getElementById("main");
const show = (...nodes) => main.replaceChildren(...nodes);
const button = (key, onclick, cls = "main") => el("button", t(key), { onclick, className: cls, type: "button" });
const openNss = async () => { const r = await send({ op: "show" }); if (r.ok) window.close(); else problem(r.error); };
const browserName = () => (navigator.brave ? "Brave" : /Edg\//.test(navigator.userAgent) ? "Edge" : "Chrome");

async function start() {
  const r = await send({ op: "list" });
  if (r.host) document.getElementById("host").textContent = r.host;
  if (r.ok) return accounts(r);
  if (r.error === "not_connected") return connect();
  problem(r.error);
}

function problem(error) {
  if (error === "locked") return show(el("p", t("locked")), button("open_nss", openNss));
  show(el("p", errorText(error)), ...(error === "only_https" ? [] : [button("retry", start)]));
}

function connect(errorKey) {
  const code = el("input", "", { inputMode: "numeric", maxLength: 7, autocomplete: "off", ariaLabel: t("code"), placeholder: "000 000" });
  const go = button("connect", submit);
  async function submit() {
    const digits = code.value.replace(/\D/g, "");
    if (digits.length !== 6) return code.focus();
    go.disabled = true;
    const r = await send({ op: "pair", code: digits, name: browserName() });
    if (r.ok) return start();
    if (r.error === "wrong_code" || r.error === "no_code") return connect(r.error);
    problem(r.error);
  }
  code.onkeydown = (e) => { if (e.key === "Enter") submit(); };
  show(el("h1", t("connect_title")), el("p", t("connect_text")), code, ...(errorKey ? [el("p", t(errorKey), { className: "err" })] : []), go);
  code.focus();
}

function accounts(r) {
  const add = button("add", async () => { const x = await send({ op: "add" }); if (x.ok) window.close(); else problem(x.error); }, "quiet");
  if (!r.accounts.length) return show(el("h1", t("none", r.host)), el("p", t("none_hint")), Object.assign(add, { className: "main" }));
  const status = el("p", "", { className: "err", hidden: true });
  const buttons = r.accounts.map((a, i) => accountButton(a, async () => {
    buttons.forEach((b) => { b.disabled = true; });
    const out = await send({ op: "fill", ref: a.ref });
    if (out.ok) return window.close();
    if (["no_fields", "moved", "blocked_page"].includes(out.error)) {
      status.hidden = false; status.textContent = errorText(out.error);
      buttons.forEach((b) => { b.disabled = false; });
    } else problem(out.error);
  }, i === 0));
  const rest = el("div", "", { className: "accounts" });
  rest.append(...buttons.slice(1));
  show(buttons[0], ...(buttons.length > 1 ? [rest] : []), status, add);
  buttons[0].focus();
}

const open = document.getElementById("open");          // the wheel, as in NSS
open.append(ruotaSvg());
open.title = open.ariaLabel = t("open_nss");
open.onclick = openNss;
start();
