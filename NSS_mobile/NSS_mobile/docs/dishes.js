// The dishes that can fill a jar. Original vector drawings, made from simple shapes; same picture every time
// (a fixed random seed per dish). Each returns SVG markup for a 100x100 square that fills the whole jar.

export const DISHES = ["sugo", "pesto", "carbonara", "amatriciana", "gricia", "ragu", "lasagne", "tiramisu"];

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
};

/** Full SVG for a dish (empty string if unknown). */
export function dishSvg(id, cls = "dish-art") {
  const draw = DRAW[id];
  if (!draw) return "";
  const seed = [...id].reduce((a, c) => a * 31 + c.charCodeAt(0), 7);
  return `<svg class="${cls}" viewBox="0 0 100 100" preserveAspectRatio="xMidYMid slice" aria-hidden="true">${draw(rng(seed))}</svg>`;
}
