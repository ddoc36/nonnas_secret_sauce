/* Small surprises. They are decoration only: no network, no vault data, nothing is written except one counter. */
import { DISHES, dishSvg } from "./dishes.js";
import { getLang, t } from "./i18n.js";

export const timing = {                       // milliseconds; the tests shorten them
  tapWindow: 4000, hold: 3000, idleBoil: 30000, settingsWindow: 5000,
  leafFirst: [60000, 180000], leafNext: [120000, 300000], leafStay: 15000, tick: 1000,
};
const KEY = "nss_eggs";
const reduced = () => matchMedia("(prefers-reduced-motion: reduce)").matches;
const pick = (list) => list[Math.floor(Math.random() * list.length)];
const between = ([a, b]) => a + Math.random() * (b - a);
const it = () => getLang() === "it";

function el(tag, cls, text) {
  const e = document.createElement(tag);
  if (cls) e.className = cls;
  if (text != null) e.textContent = text;
  return e;
}
const svgNode = (cls, markup) => { const s = el("span", cls); s.setAttribute("aria-hidden", "true"); s.innerHTML = markup; return s; };   // static, trusted markup

// ------------------------------------------------------------------ 1. grandma looks at you (7 taps on the logo)
const NONNA = '<svg viewBox="0 0 160 190"><circle cx="80" cy="30" r="17" fill="#E6E6EE"/><ellipse cx="80" cy="58" rx="40" ry="34" fill="#E6E6EE"/>'
  + '<ellipse cx="80" cy="70" rx="31" ry="34" fill="#F4C9A6"/><circle cx="68" cy="66" r="10" fill="rgba(255,255,255,.35)" stroke="#3A3A3A" stroke-width="2.4"/>'
  + '<circle cx="92" cy="66" r="10" fill="rgba(255,255,255,.35)" stroke="#3A3A3A" stroke-width="2.4"/><path d="M78 66h4" stroke="#3A3A3A" stroke-width="2.4"/>'
  + '<circle cx="68" cy="67" r="2.6" fill="#2B2B2B"/><circle cx="92" cy="67" r="2.6" fill="#2B2B2B"/>'
  + '<circle cx="60" cy="82" r="5" fill="#F0907F" opacity=".55"/><circle cx="100" cy="82" r="5" fill="#F0907F" opacity=".55"/>'
  + '<path d="M68 86q12 11 24 0" fill="none" stroke="#9C3B2E" stroke-width="3" stroke-linecap="round"/>'
  + '<path d="M26 190Q26 118 80 110Q134 118 134 190Z" fill="#D32F2F"/><path d="M54 190L59 124Q80 134 101 124L106 190Z" fill="#FFF6E5"/>'
  + '<path d="M128 170L146 112" stroke="#A9743F" stroke-width="6" stroke-linecap="round"/><ellipse cx="148" cy="104" rx="8" ry="12" fill="#B98350" transform="rotate(16 148 104)"/></svg>';
const NONNA_SAYS = {
  it: ["Hai mangiato?", "Mangia, che sei magro!", "Hai messo il cappotto?", "Chiama ogni tanto, eh!"],
  en: ["Have you eaten?", "Eat, you look thin!", "Did you wear a coat?", "Call once in a while, will you!"],
};
let taps = [];
function nonna() {
  document.querySelector(".egg-nonna")?.remove();
  const box = el("div", "egg-nonna");
  box.setAttribute("aria-hidden", "true");
  box.append(svgNode("egg-nonna-art", NONNA), el("div", "egg-bubble", pick(NONNA_SAYS[it() ? "it" : "en"])));
  document.body.append(box);
  setTimeout(() => box.remove(), reduced() ? 3000 : 3300);
}
function onLogoTap(e) {
  const logo = e.target.closest?.(".logo-stage, .side-logo");
  if (!logo || logo.closest(".gate")) return;
  const now = Date.now();
  taps = taps.filter((x) => now - x < timing.tapWindow);
  taps.push(now);
  if (taps.length >= 7) { taps = []; nonna(); }
}

// ------------------------------------------------------------------ 2. tasting the sauce (hold a jar)
let hold = null, swallow = 0, holding = false;
function taste(jar) {
  jar.classList.remove("taste"); void jar.offsetWidth; jar.classList.add("taste");
  for (let k = 0; k < 3; k++) {
    const w = el("i", "egg-wisp");
    w.style.setProperty("--k", String(k));
    jar.append(w);
    setTimeout(() => w.remove(), 2200);
  }
  const m = el("b", "egg-mmm", "mmm…");
  jar.append(m);
  setTimeout(() => { m.remove(); jar.classList.remove("taste"); }, 2200);
}
function holdStart(e) {
  const jar = e.target.closest?.(".jar");
  if (!jar || e.button > 0) return;
  holdCancel();
  hold = { jar, x: e.clientX, y: e.clientY, timer: setTimeout(() => { swallow = Date.now() + 1500; taste(jar); hold = null; }, timing.hold) };
  holding = true;
}
function holdMove(e) { if (hold && Math.hypot(e.clientX - hold.x, e.clientY - hold.y) > 12) holdCancel(); }
function holdCancel() { if (hold) clearTimeout(hold.timer); hold = null; setTimeout(() => { holding = false; }, 400); }
function onClickCapture(e) {                  // the press that opened the lid must not also open the jar's menu
  if (swallow > Date.now() && e.target.closest?.(".jar")) { e.stopPropagation(); e.preventDefault(); swallow = 0; }
}

// ------------------------------------------------------------------ 3. the pot boils (30 s of nothing on the login screen)
let lastTouch = Date.now(), boiling = false;
function stopBoil() {
  if (!boiling) return;
  boiling = false;
  document.querySelector(".logo-stage")?.classList.remove("boil");
  document.querySelectorAll(".egg-bub").forEach((b) => b.remove());
}
function startBoil() {
  const st = document.querySelector(".logo-stage");
  if (!st || boiling || reduced()) return;
  boiling = true;
  st.classList.add("boil");
  for (let k = 0; k < 14; k++) {
    const b = el("i", "egg-bub");
    b.style.setProperty("--x", `${8 + ((k * 53) % 84)}%`);
    b.style.setProperty("--d", `${1.4 + (k % 5) * 0.35}s`);
    b.style.setProperty("--w", `${-(k * 0.23)}s`);
    b.style.setProperty("--s", `${6 + (k % 4) * 4}px`);
    st.append(b);
  }
}
function touched() { lastTouch = Date.now(); stopBoil(); }

// ------------------------------------------------------------------ 4. secret recipe (search for "nonna")
const RECIPES = {
  it: {
    sugo: "Soffritto lento, pomodoro, basilico a fine cottura.", pesto: "Basilico, pinoli, parmigiano e olio, sempre a freddo.",
    carbonara: "Guanciale, uova, pecorino e pepe. Panna mai.", amatriciana: "Guanciale, pomodoro, pecorino e un po' di peperoncino.",
    gricia: "Guanciale e pecorino: la carbonara senza uova.", ragu: "Carne, soffritto e ore di fuoco dolce, la domenica.",
    lasagne: "Sfoglia, ragù, besciamella e parmigiano, a strati pazienti.", tiramisu: "Savoiardi, caffè, mascarpone e cacao, una notte in frigo.",
  },
  en: {
    sugo: "Slow soffritto, tomatoes, basil at the very end.", pesto: "Basil, pine nuts, parmesan and oil, always cold.",
    carbonara: "Guanciale, eggs, pecorino and pepper. Never cream.", amatriciana: "Guanciale, tomato, pecorino and a little chilli.",
    gricia: "Guanciale and pecorino: carbonara without the eggs.", ragu: "Meat, soffritto and hours of gentle heat, on Sunday.",
    lasagne: "Pasta sheets, ragù, béchamel and parmesan, in patient layers.", tiramisu: "Ladyfingers, coffee, mascarpone and cocoa, a night in the fridge.",
  },
};
const PROVERBS = {
  it: ["A tavola non s'invecchia.", "L'appetito vien mangiando.", "Chi va piano va sano e va lontano.", "Chi ben comincia è a metà dell'opera."],
  en: ["At the table one never grows old.", "Appetite comes with eating.", "Slow and steady wins the race.", "Well begun is half done."],
};
let recipe = null;
export function recipeCard(query) {
  if (query.trim().toLowerCase() !== "nonna") { recipe = null; return null; }
  recipe ??= { dish: pick(DISHES), proverb: Math.floor(Math.random() * 4) };
  const lang = it() ? "it" : "en";
  const card = el("div", "egg-recipe");
  const art = svgNode("egg-recipe-art", dishSvg(recipe.dish));
  card.append(art, el("div", "egg-recipe-body", ""));
  const body = card.lastChild;
  body.append(el("b", "", t("dish_" + recipe.dish)), el("span", "", RECIPES[lang][recipe.dish]), el("i", "", `“${PROVERBS[lang][recipe.proverb]}”`));
  return card;
}

// ------------------------------------------------------------------ 5. parmesan (open the settings three times in a row)
let opened = [];
function parmesan() {
  const host = document.querySelector("dialog[open]") ?? document.body;     // a dialog sits above the page, so the flakes go inside it
  const rain = el("div", "egg-rain");
  rain.setAttribute("aria-hidden", "true");
  for (let k = 0; k < 46; k++) {
    const f = el("i", "egg-flake");
    f.style.setProperty("--x", `${(k * 23 + Math.random() * 20) % 100}%`);
    f.style.setProperty("--d", `${0.9 + Math.random() * 0.7}s`);
    f.style.setProperty("--w", `${Math.random() * 0.35}s`);
    f.style.setProperty("--r", `${Math.floor(Math.random() * 360)}deg`);
    rain.append(f);
  }
  host.append(rain);
  setTimeout(() => rain.remove(), 2000);
}
export function settingsOpened() {
  const now = Date.now();
  opened = opened.filter((x) => now - x < timing.settingsWindow);
  opened.push(now);
  if (opened.length >= 3) { opened = []; setTimeout(parmesan, 120); }
}

// ------------------------------------------------------------------ 7. lucky basil (a leaf that stands still)
let nextLeaf = 0;
const LEAF = '<svg viewBox="0 0 40 24"><path d="M2 12C10 0 30 0 38 12C30 24 10 24 2 12Z" fill="#73BC47" stroke="#C8EC96" stroke-width="1"/><path d="M4 12H36" stroke="#E9F9CF" stroke-width="1.4" fill="none"/></svg>';
function goldenJars() {
  const jars = document.querySelector(".jars");
  if (!jars) return;
  jars.classList.remove("gold"); void jars.offsetWidth; jars.classList.add("gold");
  setTimeout(() => jars.classList.remove("gold"), 2200);
}
function showLeaf() {
  if (document.querySelector(".egg-leaf")) return;
  const leaf = el("button", "egg-leaf");
  leaf.type = "button";
  leaf.setAttribute("aria-label", it() ? "Foglia di basilico" : "Basil leaf");
  leaf.innerHTML = LEAF;                                                    // static, trusted markup
  leaf.style.setProperty("--x", `${8 + Math.random() * 78}%`);
  leaf.style.setProperty("--y", `${64 + Math.random() * 24}%`);
  leaf.style.setProperty("--a", `${Math.floor(Math.random() * 50 - 25)}deg`);
  leaf.addEventListener("click", () => { leaf.remove(); goldenJars(); });
  document.body.append(leaf);
  setTimeout(() => leaf.remove(), timing.leafStay);
}

// ------------------------------------------------------------------ 8. a hundred times in the kitchen
function counter() { try { return JSON.parse(localStorage.getItem(KEY)) ?? {}; } catch { return {}; } }
export function unlocked() {
  try {
    const c = counter();
    if (!(c.n >= 100)) localStorage.setItem(KEY, JSON.stringify({ n: (Number.isInteger(c.n) ? c.n : 0) + 1, done: !!c.done }));
  } catch { /* nothing to do */ }
}
export function hundredCheck() {                                            // the message once, when 100 is reached
  const c = counter();
  if (!(c.n >= 100) || c.done) return null;
  try { localStorage.setItem(KEY, JSON.stringify({ n: c.n, done: true })); } catch { return null; }
  return it()
    ? { title: "Buon appetito!", text: "Hai cucinato 100 volte! Grazie di tenere i tuoi segreti in pentola con NSS." }
    : { title: "Bon appétit!", text: "You've cooked 100 times! Thanks for keeping your secrets in the pot with NSS." };
}

// ------------------------------------------------------------------ wiring
let started = false;
export function init() {
  if (started) return;
  started = true;
  addEventListener("click", onLogoTap, true);
  addEventListener("click", onClickCapture, true);
  addEventListener("pointerdown", holdStart, true);
  addEventListener("pointermove", holdMove, true);
  for (const ev of ["pointerup", "pointercancel", "dragstart"]) addEventListener(ev, holdCancel, true);
  addEventListener("contextmenu", (e) => { if (holding && e.target.closest?.(".jar")) e.preventDefault(); }, true);
  for (const ev of ["pointerdown", "keydown", "touchstart", "wheel"]) addEventListener(ev, touched, { passive: true, capture: true });
  setInterval(() => {
    const now = Date.now();
    const login = document.querySelector(".center.login") && !document.querySelector("dialog[open]") && !document.querySelector(".cook");
    if (login && !boiling && now - lastTouch >= timing.idleBoil) startBoil();
    if (!login) stopBoil();
    if (document.querySelector(".jars") && !document.querySelector("dialog[open]") && !document.hidden) {
      if (!nextLeaf) nextLeaf = now + between(timing.leafFirst);
      else if (now >= nextLeaf) { nextLeaf = now + between(timing.leafNext); showLeaf(); }
    } else if (!document.querySelector(".shell")) nextLeaf = 0;
  }, timing.tick);
}
