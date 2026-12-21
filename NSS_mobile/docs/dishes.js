// The dishes that can fill a jar. Original vector drawings, made from simple shapes; same picture every time
// (a fixed random seed per dish). Each returns SVG markup for a 100x100 square that fills the whole jar.

export const DISHES = ["sugo", "pesto", "carbonara", "amatriciana", "gricia", "ragu", "lasagne", "tiramisu", "panzerotto", "focaccia"];

function rng(seed) {                                  // small deterministic random generator (mulberry32)
  return () => {
    seed |= 0; seed = (seed + 0x6D2B79F5) | 0;
    let t = Math.imul(seed ^ (seed >>> 15), 1 | seed);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}
const f = (n) => n.toFixed(1);
const OUT = "#1a0a05";

function scatter(r, n, draw, margin = 4) {
  let s = "";
  for (let i = 0; i < n; i++) s += draw(margin + r() * (100 - 2 * margin), margin + r() * (100 - 2 * margin), r() * 360, i);
  return s;
}
const fusillo = (c1, c2) => (x, y, a) =>
  `<g transform="translate(${f(x)} ${f(y)}) rotate(${f(a)})"><rect x="-8" y="-3.4" width="16" height="6.8" rx="3.4" fill="${c1}" stroke="${OUT}" stroke-width=".8"/>`
  + `<path d="M-4.5 -3.2l-2.2 6.4M-.5 -3.4l-2.2 6.8M3.5 -3.4l-2.2 6.8M7 -2.6l-1.6 5" stroke="${c2}" stroke-width="1.6" stroke-linecap="round"/></g>`;
const basil = (x, y, a, s = 1) =>
  `<g transform="translate(${f(x)} ${f(y)}) rotate(${f(a)}) scale(${s})"><path d="M-9 0C-4 -6 4 -6 9 0C4 6 -4 6 -9 0Z" fill="#4E9A3C" stroke="#123A14" stroke-width=".8"/>`
  + `<path d="M-7 0H8" stroke="#C8EC96" stroke-width=".7" opacity=".8"/></g>`;
const guanciale = (x, y, a) =>
  `<g transform="translate(${f(x)} ${f(y)}) rotate(${f(a)})"><rect x="-4.5" y="-3" width="9" height="6" rx="1.4" fill="#F2C4B0" stroke="${OUT}" stroke-width=".6"/>`
  + `<rect x="-4.5" y="-3" width="9" height="2.2" rx="1" fill="#B5543E"/></g>`;
const dots = (r, n, color, size) => scatter(r, n, (x, y) => `<circle cx="${f(x)}" cy="${f(y)}" r="${f(size * (0.6 + r() * 0.6))}" fill="${color}"/>`, 1);
const strands = (r, n, color, edge, width) => scatter(r, n, (x, y) => {
  const dx = 20 + r() * 25, dy = (r() - 0.5) * 30;
  return `<path d="M${f(x - dx)} ${f(y)}q${f(dx / 2)} ${f(dy)} ${f(dx)} 0t${f(dx)} 0" fill="none" stroke="${edge}" stroke-width="${width + 1.4}" stroke-linecap="round"/>`
    + `<path d="M${f(x - dx)} ${f(y)}q${f(dx / 2)} ${f(dy)} ${f(dx)} 0t${f(dx)} 0" fill="none" stroke="${color}" stroke-width="${width}" stroke-linecap="round"/>`;
}, -10);
const tube = (x, y, a) =>
  `<g transform="translate(${f(x)} ${f(y)}) rotate(${f(a)})"><rect x="-8" y="-4" width="16" height="8" rx="2" fill="#F1DFAE" stroke="${OUT}" stroke-width=".7"/>`
  + `<path d="M-7 -1.6H7M-7 1.6H7" stroke="#D9BE7A" stroke-width=".8"/><ellipse cx="8" cy="0" rx="1.6" ry="3.4" fill="#6B4A1C" stroke="${OUT}" stroke-width=".5"/></g>`;
const panzerotto = (x, y, a) =>                     // a fried half moon with a crimped edge and a little tomato showing
  `<g transform="translate(${f(x)} ${f(y)}) rotate(${f(a)})"><path d="M-16 4A16 15 0 0 1 16 4Z" fill="#E0A24A" stroke="#7A4310" stroke-width="1"/>`
  + `<path d="M-12 -2A12 10 0 0 1 12 -2" fill="none" stroke="#F3CC7E" stroke-width="2" stroke-linecap="round" opacity=".8"/>`
  + `<path d="M-15 4H15" stroke="#B9722A" stroke-width="2.2" stroke-dasharray="2.2 1.6"/>`
  + `<ellipse cx="5" cy="5.6" rx="3.4" ry="1.4" fill="#C0392B"/><ellipse cx="-3" cy="5.4" rx="2.6" ry="1.1" fill="#FFF6E0"/></g>`;
const dimple = (x, y) => `<ellipse cx="${f(x)}" cy="${f(y)}" rx="3.4" ry="2.6" fill="#D9932E"/><ellipse cx="${f(x - .6)}" cy="${f(y - .7)}" rx="2" ry="1.3" fill="#B9721C"/>`;
const pomodorino = (x, y, a) =>                     // half a cherry tomato, cut side up
  `<g transform="translate(${f(x)} ${f(y)}) rotate(${f(a)})"><circle r="6.2" fill="#D32F2F" stroke="${OUT}" stroke-width=".8"/>`
  + `<circle r="4.4" fill="#F05A44"/><path d="M0 -3.6V3.6M-3.1 -1.8L3.1 1.8M-3.1 1.8L3.1 -1.8" stroke="#C62828" stroke-width=".9"/>`
  + `<circle cx="-1.6" cy="-1.2" r=".8" fill="#FFE49A"/><circle cx="1.8" cy=".8" r=".8" fill="#FFE49A"/><circle cx="-.4" cy="2" r=".7" fill="#FFE49A"/>`
  + `<path d="M-3.4 -4.2A5.4 5.4 0 0 1 1.6 -5.2" stroke="#FFB4A2" stroke-width="1" fill="none" stroke-linecap="round"/></g>`;
const oliva = (x, y, a) => `<g transform="translate(${f(x)} ${f(y)}) rotate(${f(a)})"><ellipse rx="3.6" ry="2.7" fill="#2A1E26" stroke="${OUT}" stroke-width=".6"/>`
  + `<ellipse rx="1.3" ry=".9" fill="#5A4A52"/><path d="M-2.4 -1.4Q-1 -2.4 .8 -2.1" stroke="#9A8A92" stroke-width=".6" fill="none"/></g>`;
const origano = (x, y, a) => `<path transform="translate(${f(x)} ${f(y)}) rotate(${f(a)})" d="M-1.2 0Q0 -1 1.2 0Q0 1 -1.2 0Z" fill="#4F6E2A"/>`;
const wavyBand = (y, h, color, edge, amp, r) => {
  let d = `M0 ${f(y)}`;
  for (let x = 0; x <= 100; x += 10) d += `Q${x + 5} ${f(y + (r() - 0.5) * amp * 2)} ${x + 10} ${f(y)}`;
  return `<path d="${d}V${f(y + h)}H0Z" fill="${color}" stroke="${edge}" stroke-width=".8"/>`;
};

const DRAW = {
  sugo(r) {
    return `<rect width="100" height="100" fill="#B71C1C"/>` + dots(r, 30, "#E04128", 3)
      + scatter(r, 26, fusillo("#E04128", "#8E1B1B")) + basil(70, 24, -20, 1.2) + basil(28, 78, 30);
  },
  pesto(r) {
    return `<rect width="100" height="100" fill="#4E7F2A"/>` + dots(r, 40, "#73BC47", 3)
      + scatter(r, 24, fusillo("#9CCB5E", "#3F6B22")) + dots(r, 14, "#F5E6B8", 1.6) + basil(66, 30, 10, 1.3);
  },
  carbonara(r) {
    return `<rect width="100" height="100" fill="#F2D27A"/>` + strands(r, 22, "#F7DE8C", "#C79A2E", 3.2)
      + scatter(r, 12, guanciale) + dots(r, 60, "#2B2118", 0.7);
  },
  amatriciana(r) {
    return `<rect width="100" height="100" fill="#C0392B"/>` + strands(r, 18, "#E8613C", "#7A1209", 4.4)
      + scatter(r, 12, guanciale) + dots(r, 40, "#FFF4DA", 0.9);
  },
  gricia(r) {
    return `<rect width="100" height="100" fill="#EAD9A6"/>` + scatter(r, 22, tube)
      + scatter(r, 12, guanciale) + dots(r, 70, "#2B2118", 0.7) + dots(r, 30, "#FFFFFF", 0.8);
  },
  ragu(r) {
    return `<rect width="100" height="100" fill="#7B2A14"/>` + strands(r, 16, "#F0C860", "#8A5A14", 5.5)
      + dots(r, 70, "#4A1608", 1.6) + dots(r, 25, "#A8442A", 1.4);
  },
  lasagne(r) {
    let s = `<rect width="100" height="100" fill="#F1DFAE"/>`;
    const layers = [["#E8C25A", "#9A6B12"], ["#A8321C", "#5E0E07"], ["#FFF6E0", "#C9B48A"]];
    for (let k = 0; k < 9; k++) { const [c, e] = layers[k % 3]; s += wavyBand(4 + k * 11, 12, c, e, 2.2, r); }
    return s + `<path d="M0 0H100V7Q50 12 0 7Z" fill="#C0742A" opacity=".85"/>` + dots(r, 10, "#4E9A3C", 1.3);
  },
  tiramisu(r) {
    let s = `<rect width="100" height="100" fill="#FFF3DC"/>`;
    const layers = [["#FFF6E5", "#E3CFA8"], ["#7A4A2A", "#4A2814"]];
    for (let k = 0; k < 8; k++) { const [c, e] = layers[k % 2]; s += wavyBand(10 + k * 12, 13, c, e, 1.4, r); }
    return s + `<rect width="100" height="12" fill="#5A3218"/>` + dots(r, 90, "#3A1F0C", 1.1) + dots(r, 18, "#8B5A2B", 1.4);
  },
  focaccia(r) {                                     // focaccia pugliese: dimples of oil, cherry tomatoes, olives, oregano
    let s = `<rect width="100" height="100" fill="#EDB35A"/>` + dots(r, 40, "#F6CB78", 3.2) + dots(r, 30, "#E39E3E", 2.4);
    s += scatter(r, 26, (x, y) => dimple(x, y), 2) + dots(r, 12, "rgba(255,240,190,.55)", 2.6);
    for (const [x, y, a] of [[18, 16, 10], [52, 12, 40], [84, 22, -20], [30, 42, 70], [66, 40, 5], [12, 70, -30], [46, 66, 25], [82, 62, 60], [28, 92, 15], [62, 90, -45], [94, 88, 30], [-2, 34, 0]]) s += pomodorino(x, y, a);
    for (const [x, y, a] of [[38, 26, 20], [74, 30, -30], [20, 54, 50], [56, 52, 0], [88, 44, 80], [40, 82, -20], [76, 78, 35], [8, 88, 10]]) s += oliva(x, y, a);
    return s + scatter(r, 70, origano, 1) + dots(r, 30, "#FFF6DA", .6);
  },
  panzerotto(r) {
    let s = `<rect width="100" height="100" fill="#F5D28A"/>` + dots(r, 50, "#E9B862", 2.4);
    for (const [x, y, a] of [[22, 20, -12], [70, 16, 14], [48, 44, 4], [18, 68, 10], [76, 66, -10], [46, 92, 6], [96, 40, -20], [0, 40, 18]]) s += panzerotto(x, y, a);
    return s + dots(r, 30, "#C98A36", 0.8);
  },
};

/** Full SVG for a dish (empty string if unknown). */
export function dishSvg(id, cls = "dish-art") {
  const draw = DRAW[id];
  if (!draw) return "";
  const seed = [...id].reduce((a, c) => a * 31 + c.charCodeAt(0), 7);
  return `<svg class="${cls}" viewBox="0 0 100 100" preserveAspectRatio="xMidYMid slice" aria-hidden="true">${draw(rng(seed))}</svg>`;
}
