// The only part of the extension that talks to NSS and the only one that ever holds a login, for the moment it takes to
// fill it in. Who may ask for what:
//   the script inside the web page (page.js)  ->  "is there something to suggest here?" (yes / locked / no), "fill it in if
//   there is one account only" and "this login was just typed". It is never told an account, a password or what NSS knows.
//   the extension's own windows (popup, suggest)  ->  the list of accounts, without passwords, "fill this one", "save it"
// The website is always read from the browser itself, never from the message.
const HOST = "app.nss.vault";
const OWN = `chrome-extension://${chrome.runtime.id}`;
chrome.storage.local.setAccessLevel?.({ accessLevel: "TRUSTED_CONTEXTS" });      // web pages' side cannot read the token

// ---- NSS, through the small program the browser starts: one question at a time, in order
let port = null, waiting = null, line = Promise.resolve();
function ask(msg) {
  const turn = line.then(() => new Promise((resolve) => {
    const timer = setTimeout(() => finish({ ok: false, error: "busy" }), 8000);
    const finish = (m) => { clearTimeout(timer); waiting = null; resolve(m ?? { ok: false, error: "unexpected" }); };
    waiting = finish;
    try {
      if (!port) {
        const p = port = chrome.runtime.connectNative(HOST);
        p.onMessage.addListener((m) => { if (port === p) waiting?.(m); });
        p.onDisconnect.addListener(() => { void chrome.runtime.lastError; if (port === p) { port = null; waiting?.({ ok: false, error: "no_host" }); } });
      }
      port.postMessage(msg);
    } catch { port = null; finish({ ok: false, error: "no_host" }); }
  })).then((m) => {
    if (m.error === "busy") { port?.disconnect(); port = null; }      // a late answer must never be taken for the next one
    return m;
  });
  line = turn.catch(() => {});
  return turn;
}

const token = async () => (await chrome.storage.local.get("token")).token ?? "";
const site = (tab) => { try { const u = new URL(tab.url); return u.protocol === "https:" ? u : null; } catch { return null; } };
const list = async (host) => ask({ op: "list", token: await token(), host });

async function fill(tab, ref) {
  const u = site(tab);
  if (!u) return { ok: false, error: "only_https" };
  const r = await ask({ op: "get", token: await token(), host: u.hostname, ref });
  if (!r.ok) return r;
  try {
    const target = { tabId: tab.id, frameIds: [0] };                               // the page itself, never the frames inside it
    await chrome.scripting.executeScript({ target, files: ["fields.js"] });
    const [{ result: out }] = await chrome.scripting.executeScript({ target, func: (o, a, b) => globalThis.nssFields.fill(o, a, b), args: [u.origin, r.user, r.pass] });
    if (out?.moved) return { ok: false, error: "moved" };
    return out?.user || out?.pass ? { ok: true } : { ok: false, error: "no_fields" };
  } catch { return { ok: false, error: "blocked_page" }; }
}

// ---- logins just typed on a page, waiting for "Save" or "Don't save": only in memory, a few minutes, one for each tab
const typed = new Map(), refused = new Set(), KEEP = 3 * 60_000;
const sameOwner = (a, b) => a === b || a.endsWith("." + b) || b.endsWith("." + a);  // after the login, "www" or the parent site
const bare = (host) => host.replace(/^www\./, "");
const waitingFor = (tab) => { const p = typed.get(tab.id), u = site(tab); return p && u && sameOwner(p.host, bare(u.hostname)) ? p : null; };
function forget(id) { clearTimeout(typed.get(id)?.timer); typed.delete(id); }
chrome.tabs.onRemoved.addListener(forget);

async function remember(tab, u, msg) {
  const user = String(msg.user ?? "").slice(0, 300), pass = String(msg.pass ?? "").slice(0, 1000), host = bare(u.hostname);
  const old = typed.get(tab.id);
  forget(tab.id);
  const p = { host, user: user || (old && sameOwner(old.host, host) ? old.user : ""), pass, state: "", timer: setTimeout(() => forget(tab.id), KEEP) };
  typed.set(tab.id, p);                                                             // no password yet: the first of two steps
  if (pass) await (p.checked = check(tab, p));
}

async function check(tab, p) {
  const { host, pass } = p, r = await ask({ op: "check", token: await token(), host, user: p.user, pass });
  if (typed.get(tab.id) !== p) return;
  if (r.ok && r.state !== "same" && !refused.has(`${host} ${p.user}`)) p.state = r.state;
  else if (r.error === "locked") p.state = "locked";
  else forget(tab.id);                                                              // already in NSS, or NSS is not there
}

async function fromPage(msg, tab, top) {
  const u = site(tab);
  if (!u || !top || !(await token())) return "";                                 // not connected: stay silent
  if (msg.op === "typed") { await remember(tab, u, msg); return ""; }
  if (msg.op === "saved?") { await waitingFor(tab)?.checked; return waitingFor(tab)?.state ? "save" : ""; }
  if (msg.op === "auto") {
    const r = await list(u.hostname);
    return r.ok && r.accounts.length === 1 && r.accounts[0].exact && (await fill(tab, r.accounts[0].ref)).ok ? "filled" : "";
  }
  if (msg.op !== "hint") return "";
  const r = await list(u.hostname);
  return r.ok ? (r.accounts.length ? "accounts" : "") : r.error === "locked" ? "locked" : "";
}

async function fromExtension(msg, tab) {
  const u = tab && site(tab);
  const tell = (m) => chrome.tabs.sendMessage(tab.id, m, { frameId: 0 }).catch(() => {});
  switch (msg.op) {
    case "list": return u ? { ...(await list(u.hostname)), host: u.hostname } : { ok: false, error: "only_https" };
    case "fill": { const r = await fill(tab, msg.ref); if (r.ok) tell({ op: "close" }); return r; }
    case "pair": {
      const r = await ask({ op: "pair", code: msg.code, name: msg.name });
      if (r.ok) await chrome.storage.local.set({ token: r.token });
      return { ok: r.ok, error: r.error };
    }
    case "pending": { const p = u && waitingFor(tab); return p?.state ? { ok: true, host: p.host, user: p.user, state: p.state } : { ok: false, error: "gone" }; }
    case "reveal": { const p = u && waitingFor(tab); return p?.state ? { ok: true, pass: p.pass } : { ok: false, error: "gone" }; }   // the eye
    case "refuse": { const p = u && waitingFor(tab); if (p) { refused.add(`${p.host} ${p.user}`); forget(tab.id); } return { ok: true }; }
    case "save": {
      const p = u && waitingFor(tab);
      if (!p?.state) return { ok: false, error: "gone" };
      const name = typeof msg.user === "string" ? msg.user.trim().slice(0, 300) : p.user;
      if (name !== p.user || p.state === "locked") {                                // corrected with the pencil, or NSS was locked: what it knows is asked again
        p.user = name;
        refused.delete(`${p.host} ${name}`);
        await check(tab, p);
        if (typed.get(tab.id) !== p) return { ok: true };                           // this very login is already in NSS
        if (p.state === "changed" && !msg.update) return { ok: false, error: "changed" };   // never replace a password without saying so
      }
      const r = await ask({ op: "save", token: await token(), host: p.host, user: p.user, pass: p.pass });
      if (r.ok) forget(tab.id); else if (r.error === "locked") { p.state = "locked"; ask({ op: "show" }); }
      return { ok: r.ok, error: r.error };
    }
    case "add": return u ? ask({ op: "add", token: await token(), host: u.hostname }) : { ok: false, error: "only_https" };
    case "show": return ask({ op: "show" });
    case "theme": {                                                                 // what NSS looks like now; closed NSS: as last time
      const r = await ask({ op: "theme" });
      if (r.ok && r.theme) await chrome.storage.local.set({ theme: r.theme });
      if (r.ok && ["en", "it"].includes(r.lang)) await chrome.storage.local.set({ lang: r.lang });
      const kept = await chrome.storage.local.get(["theme", "lang"]);
      return { ok: true, theme: kept.theme ?? "dark", lang: kept.lang };
    }
    case "size": case "close": tell({ op: msg.op, height: msg.height }); return { ok: true };
  }
  return { ok: false, error: "unexpected" };
}

chrome.runtime.onMessage.addListener((msg, sender, reply) => {
  if (sender.id !== chrome.runtime.id || !msg || typeof msg !== "object") return false;
  if (sender.origin === OWN) {                                                     // set by the browser: a page cannot fake it
    const tab = sender.tab ? chrome.tabs.get(sender.tab.id) : chrome.tabs.query({ active: true, lastFocusedWindow: true }).then((t) => t[0]);
    tab.then((t) => fromExtension(msg, t)).then(reply, () => reply({ ok: false, error: "unexpected" }));
  } else if (sender.tab) {
    chrome.tabs.get(sender.tab.id).then((t) => fromPage(msg, t, sender.frameId === 0)).then(reply, () => reply(""));
  } else return false;
  return true;
});
