// The party for a pasta format that was found: the logo with a combination lock, the lid flies off, the pasta comes out.
// No style="" attributes here (the CSP forbids them): looks are in style.css, numbers are set from JavaScript.
import { pastaSvg } from "./pasta.js";

const K = "#141414", G = "#73BC47";
const BODY = "M46 97Q46 88 56 84C90 66 150 70 150 70H362C362 70 422 66 456 84Q466 88 466 97V235C466 345 400 420 262 487Q256 490 250 487C112 420 46 345 46 235Z";
const LEAVES = '<path d="M152 66C190 52 234 62 256 96C216 114 168 100 152 66Z"/><path d="M148 136C158 104 202 90 256 96C238 142 188 150 148 136Z"/>';
const SHIELD = `<g stroke-linejoin="round" stroke-linecap="round"><path d="${BODY}" fill="#E04128"/>`
  + '<path d="M256 70H362C362 70 422 66 456 84Q466 88 466 97V235C466 345 400 420 262 487Q259 488.5 256 488.5Z" fill="#B8261A"/>'
  + `<path d="${BODY}" fill="none" stroke="${K}" stroke-width="20"/><path d="M112 158Q122 198 108 254" fill="none" stroke="#F26A4C" stroke-width="26"/>`
  + `<path d="M254 96L266 44" fill="none" stroke="${K}" stroke-width="66"/><g fill="#3F8F3A" stroke="${K}" stroke-width="20">${LEAVES}<g transform="matrix(-1 0 0 1 512 0)">${LEAVES}</g></g>`
  + '<path d="M254 100L266 44" fill="none" stroke="#3F8F3A" stroke-width="28"/></g>';

// three wheels with numbers: each one stops a moment after the one before
// from the digit it shows at the start (k = 10) the wheel turns down to the one of the code (k = 0)
const digits = (start, end) => Array.from({ length: 11 }, (_, k) =>
  `<text x="42" y="${82 + (k - 10) * 108}" text-anchor="middle" font-size="80" font-weight="800" font-family="sans-serif" fill="${K}">${k === 10 ? start : (end + k) % 10}</text>`).join("");
// each secret has its number: the panzerotto is the first, the little stars the second
const CODES = { panzerotto: "001", stellina: "002", medaglione: "003" };
const START = [7, 4, 9];
const wheels = (code) => `<rect x="106" y="200" width="300" height="140" rx="26" fill="#2A2826" stroke="${K}" stroke-width="14"/>`
  + [124, 214, 304].map((x, i) =>
    `<svg x="${x}" y="216" width="84" height="108" viewBox="0 0 84 108"><rect width="84" height="108" rx="12" fill="#F4F0EC"/><g class="roll w${i}">${digits(START[i], Number(code[i]))}</g></svg>`
    + `<rect class="good w${i}" x="${x}" y="216" width="84" height="108" rx="12" fill="none" stroke="${G}" stroke-width="12"/>`).join("");

const drawing = (cls, inner) => document.importNode(new DOMParser().parseFromString(
  `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 20 512 490" class="${cls}" aria-hidden="true">${inner}</svg>`, "image/svg+xml").documentElement, true);
const el = (cls, ...kids) => { const e = document.createElement("span"); e.className = cls; e.append(...kids); return e; };
const HUES = ["#E04128", "#73BC47", "#3F8F3A", "#F26A4C", "#B8261A"];

/** One whole run of the animation. `pasta` is the id of the format that was found. */
export function vault(pasta) {
  const art = el("egg-art " + pasta, pastaSvg(pasta));
  const bits = Array.from({ length: 28 }, (_, k) => {
    const a = (k / 28) * 6.283, r = 80 + (k % 4) * 22, bit = el(k % 3 ? "egg-bit" : "egg-bit round");
    bit.style.background = HUES[k % 5];
    bit.style.setProperty("--x", Math.round(Math.cos(a) * r) + "px");
    bit.style.setProperty("--y", Math.round(Math.sin(a) * r) + "px");
    bit.style.animationDelay = (1.45 + (k % 4) * 0.05).toFixed(2) + "s";
    return bit;
  });
  const lock = el("egg-lock", drawing("lid", SHIELD), drawing("base", SHIELD), drawing("mech", wheels(CODES[pasta])));
  return el("egg-vault " + pasta, el("egg-glow"), lock, art, ...bits);
}
