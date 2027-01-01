/* Merging two copies of the accounts (this phone and Google Drive). Pure functions, the same as sync.py on the computer:
 * tests/sync_cases.json (in NSS_desktop) checks that both give the same answers.
 *
 * Every account has:
 *   id     never changes                     mod    when it was last changed (milliseconds)
 *   use    {"device": [copies, fills]}: each device counts only its own, so counts are never lost or doubled
 *   pasta  its pasta format                  color  0-15, an index into COLORS (new ones only at the end)
 * Deleted accounts leave {"id": when} in data.gone, so they do not come back from the other device. */
export const PASTA = ["penne", "rigatoni", "mezze", "ditali", "fusilli", "cavatappi", "farfalle", "conchiglie",
  "orecchiette", "lumache", "casarecce", "mafalda", "gnocchetti", "radiatori"];
export const PASTA_NAMES = ["Penne rigate", "Rigatoni", "Mezze maniche", "Ditali rigati", "Fusilli", "Cavatappi", "Farfalle",
  "Conchiglie rigate", "Orecchiette", "Lumache rigate", "Casarecce", "Mafalda corta", "Gnocchetti sardi", "Radiatori"];
// The two that have to be found first: never given to a new account on their own.
export const HIDDEN = ["panzerotto", "stellina", "medaglione"];
export const ALL_PASTA = [...PASTA, ...HIDDEN];
// NSS 2.1.0 drops a format it does not know, and keeps a field it does not know. So in the file a found format is written as
// "found", next to one of the old formats as "pasta"; in memory "pasta" is the found one. Same as sync.py.
const STAND_IN = { panzerotto: "conchiglie", stellina: "farfalle", medaglione: "orecchiette" };
/** The account as it is written in the file. */
export const pack = (e) => (HIDDEN.includes(e.pasta) ? { ...e, pasta: STAND_IN[e.pasta], found: e.pasta } : e);
export const ALL_PASTA_NAMES = [...PASTA_NAMES, "Panzerotto", "Stelline", "Medaglione"];
export const COLORS = ["#E0452E", "#8A6BB8", "#7DB046", "#F09A2E", "#C43A60", "#EBC23C", "#3F9A68", "#F0A89C",
  "#4C7FC0", "#6DB9D8", "#2F9A92", "#DD7FA6", "#A9539B", "#9C6644", "#9B9A92", "#EFE4CE"];
export const GROW_FROM = 5;                      // until the most used account has this many uses, all the tiles are equal
const te = new TextEncoder();
const has = (o, k) => Object.prototype.hasOwnProperty.call(o, k);
const count = (v) => Number.isSafeInteger(v) && v >= 0;
const plain = (v) => v !== null && typeof v === "object" && !Array.isArray(v);
const pairs = (o) => Object.entries(o).filter(([k]) => k !== "__proto__" && k.length <= 64);
const hex = (b) => Array.from(b, (x) => x.toString(16).padStart(2, "0")).join("");

/** Drops the fields of this file that are not well formed (a crafted vault must not break the app). */
export function clean(e) {
  if (!(typeof e.id === "string" && e.id.length >= 8 && e.id.length <= 64) || e.id === "__proto__") delete e.id;
  if (!count(e.mod)) delete e.mod;
  if (HIDDEN.includes(e.found)) {
    if (e.pasta === STAND_IN[e.found]) e.pasta = e.found;
    delete e.found;                                  // otherwise another format was chosen on a 2.1.0 device: that one counts
  }
  if (!ALL_PASTA.includes(e.pasta)) delete e.pasta;
  if (!(count(e.color) && e.color < COLORS.length)) delete e.color;
  if (has(e, "use")) {
    const ok = plain(e.use) ? pairs(e.use).filter(([, v]) => Array.isArray(v) && v.length === 2 && v.every(count)) : [];
    if (ok.length) e.use = Object.fromEntries(ok); else delete e.use;
  }
}
export const cleanGone = (g) => (plain(g) ? Object.fromEntries(pairs(g).filter(([, v]) => count(v))) : {});

/** The choice that appears least often; the first one if there are several. */
export function leastUsed(taken, choices) {
  const n = (c) => taken.filter((x) => x === c).length;
  return choices.reduce((best, c) => (n(c) < n(best) ? c : best));
}

/** Gives every account the fields it lacks. old=true (a vault just opened): the id comes from the content, so two copies of the
 *  same old vault get the same ids and are not doubled when they meet. */
export async function fill(entries, old) {
  const seen = new Set(entries.filter((e) => has(e, "id")).map((e) => e.id)), done = new Set();
  const colors = entries.filter((e) => has(e, "color")).map((e) => e.color), shapes = entries.filter((e) => has(e, "pasta")).map((e) => e.pasta);
  for (const e of entries) {
    if (done.has(e.id)) delete e.id;                      // the same id twice: the second one is another account
    if (!has(e, "id")) {
      for (let n = 0; ; n++) {
        e.id = old ? hex(new Uint8Array(await crypto.subtle.digest("SHA-256", te.encode([e.site, e.user, e.url ?? "", e.pass, String(n)].join("\0"))))).slice(0, 24)
          : hex(crypto.getRandomValues(new Uint8Array(12)));
        if (!seen.has(e.id)) break;
      }
      seen.add(e.id);
    }
    done.add(e.id);
    if (!has(e, "mod")) e.mod = old ? 1 : Date.now();
    if (!has(e, "color")) colors.push(e.color = leastUsed(colors, COLORS.map((_, i) => i)));
    if (!has(e, "pasta")) shapes.push(e.pasta = leastUsed(shapes, PASTA));
  }
}

/** JSON with the keys always in the same order. */
export const sorted = (v) => JSON.stringify(v, (_, x) => (plain(x) ? Object.fromEntries(Object.keys(x).sort().map((k) => [k, x[k]])) : x));
/** The account as text, without its use counts and its date. */
export const canon = ({ use, mod, ...rest }) => sorted(rest);
const compare = (a, b) => { const x = te.encode(a), y = te.encode(b); for (let i = 0; i < x.length && i < y.length; i++) if (x[i] !== y[i]) return x[i] - y[i]; return x.length - y.length; };

function mergeUse(a = {}, b = {}) {
  const at = (o, d) => (has(o, d) ? o[d] : [0, 0]);
  return Object.fromEntries(Object.keys({ ...a, ...b }).map((d) => [d, [0, 1].map((i) => Math.max(at(a, d)[i], at(b, d)[i]))]));
}

/** {entries, gone} of two copies put together. The newer version of an account wins; on a tie both devices choose the same one. */
export function merge(mine, theirs) {
  const gone = { ...mine.gone };
  for (const [k, v] of Object.entries(theirs.gone ?? {})) gone[k] = Math.max(v, has(gone, k) ? gone[k] : 0);
  const out = new Map(mine.entries.map((e) => [e.id, e]));
  for (const e of theirs.entries) {
    const m = out.get(e.id);
    if (!m) { out.set(e.id, e); continue; }
    const best = { ...((e.mod - m.mod || compare(canon(e), canon(m))) > 0 ? e : m) }, use = mergeUse(m.use, e.use);
    if (Object.keys(use).length) best.use = use;
    out.set(e.id, best);
  }
  return { entries: [...out.values()].filter((e) => (has(gone, e.id) ? gone[e.id] : 0) < e.mod), gone };
}

/** The same text for the same content, whatever the order of the accounts: tells if something has to be sent. */
export const state = (d) => sorted([[...d.entries].sort((a, b) => (a.id < b.id ? -1 : 1)), d.gone ?? {}, d.totp, d.last_step, d.head ?? 0]);

// --- how big a tile is
const sum = (l) => l.reduce((a, b) => a + b, 0);
export const uses = (e) => sum(Object.values(e.use ?? {}).map(sum));
export const fills = (e) => sum(Object.values(e.use ?? {}).map((v) => v[1]));
export function countUse(e, device, byBrowser = false) { ((e.use ??= {})[device] ??= [0, 0])[byBrowser ? 1 : 0]++; }

/** [[index, size]] from the most used account down. Sizes: 2 = the large tile (one), 1 = medium (two), 0 = small.
 *  The large one is the maximum: it never gets bigger than that, however much the account is used. */
export function ranking(entries, grow = true) {
  const order = entries.map((_, i) => i).sort((a, b) => uses(entries[b]) - uses(entries[a]) || a - b);
  if (!grow || !order.length || uses(entries[order[0]]) < GROW_FROM) return entries.map((_, i) => [i, 0]);
  return order.map((i, n) => [i, n === 0 ? 2 : n < 3 ? 1 : 0]);
}
