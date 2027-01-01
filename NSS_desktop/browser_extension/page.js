// Runs in web pages. It knows where the login boxes are and does three things:
//  1. at your first click or key on a login page, if NSS has exactly one account for this very website, it is filled in
//     (never before: a page must not be able to collect logins just by being opened, without you);
//  2. with more accounts, or after filling, it opens NSS's own little window (suggest.html) under the box in use;
//  3. when you send a login you typed yourself, it asks whether to save it in NSS.
// It is never told which accounts or passwords NSS has.
(() => {
  if (window.top !== window || document.contentType !== "text/html") return;
  let host = null, box = null, asked = 0, dismissed = false, seq = 0, tried = false, saving = false;
  const say = (msg) => chrome.runtime.sendMessage(msg).catch(() => "");      // the extension may have been updated or removed

  const close = () => { host?.remove(); host = null; box = null; saving = false; };

  function place() {
    if (!host || saving) return;
    if (!box.isConnected) return close();
    const r = box.getBoundingClientRect(), w = Math.min(Math.max(r.width, 280), 380, innerWidth - 16), h = host.offsetHeight;
    if (r.bottom < 0 || r.top > innerHeight || !r.width) return close();
    const under = r.bottom + 6 + h <= innerHeight || r.top < h + 6;
    Object.assign(host.style, { width: `${w}px`, left: `${Math.max(8, Math.min(r.left, innerWidth - w - 8))}px`, top: `${Math.round(under ? r.bottom + 6 : r.top - h - 6)}px` });
  }

  function open(field, page = "suggest.html") {
    close();
    box = field;
    saving = !field;
    host = document.createElement("div");
    host.style.cssText = "all:initial;position:fixed;inset:auto;margin:0;padding:0;border:0;background:none;overflow:visible;width:300px;height:60px;z-index:2147483647";
    const frame = document.createElement("iframe");
    frame.src = chrome.runtime.getURL(page);
    frame.title = "NSS";
    frame.style.cssText = "all:initial;display:block;width:100%;height:100%;border:0;color-scheme:light dark";
    host.attachShadow({ mode: "closed" }).append(frame);
    host.popover = "manual";                                          // the browser's top layer: above everything in the page
    (field?.closest("dialog[open]") ?? document.documentElement).append(host);
    try { host.showPopover(); } catch { /* still shown, by its z-index */ }
    host.focusFrame = () => frame.focus();
    if (saving) Object.assign(host.style, { width: `${Math.min(340, innerWidth - 24)}px`, top: "12px", right: "12px" });
    place();
  }

  async function consider(field) {
    if (!(field instanceof HTMLInputElement) || dismissed || saving || (host && box === field)) return;
    const { name, pw } = nssFields.find(field);
    if (field !== name && field !== pw) return close();
    const now = Date.now();
    if (now - asked < 300) return;
    asked = now;
    if (nssFields.done && field.value) return;
    nssFields.near = field;
    const mine = ++seq;
    const what = await say({ op: "hint" });
    if (nssFields.done && field.value) return;                       // just filled in: nothing more to suggest
    if (mine === seq && what && current() === field) open(field); else if (mine === seq && !what) close();
  }

  // 1. fill in by itself, once, at the first real click or key on the page
  async function auto() {
    if (tried || !navigator.userActivation.hasBeenActive) return;
    const { name, pw } = nssFields.find(nssFields.near);
    if (!name && !pw) return;
    tried = true;
    if (name?.value || pw?.value) return;                             // something is already there: leave it alone
    if (await say({ op: "auto" }) === "filled") close();
  }

  // 3. a login that was just typed: remember it at the moment it is sent, ask once the login box is gone
  let sent = "";
  function sending(near) {
    const v = nssFields.typed(near), key = JSON.stringify(v);
    if ((!v.pass && !v.user) || key === sent) return;
    sent = key;
    say({ op: "typed", ...v }).then(() => v.pass && offer());
  }
  // gone: seen without a login box twice in a row, a second apart, or a site that hides the form while it thinks would look like a success
  async function offer(times = 20, gone = 0) {
    if (saving) return;
    gone = nssFields.hasPassword() ? 0 : gone + 1;
    if (gone > 1) { if (await say({ op: "saved?" }) === "save" && !saving) open(null, "suggest.html#save"); return; }
    if (times) setTimeout(offer, 1000, times - 1, gone);              // still there: the site is thinking, or the login was wrong
  }

  const current = () => { let e = document.activeElement; while (e?.shadowRoot?.activeElement) e = e.shadowRoot.activeElement; return e; };
  const target = (e) => e.composedPath()[0];

  addEventListener("focusin", (e) => { if (e.isTrusted) { if (host && !saving && target(e) !== box && e.target !== host) close(); consider(target(e)); } }, true);
  addEventListener("pointerup", (e) => { if (e.isTrusted) auto(); }, true);
  addEventListener("keyup", (e) => { if (e.isTrusted) auto(); }, true);
  addEventListener("submit", (e) => { if (e.isTrusted) sending(e.target.querySelector("input")); }, true);
  addEventListener("click", (e) => {                                   // sites that send the login without a real form
    if (!e.isTrusted) return;
    const b = e.composedPath().find((x) => x instanceof HTMLElement && x.matches("button, input[type=submit], [role=button]"));
    if (b) { const { name, pw } = nssFields.find(null); if (pw?.value || name?.value) sending(pw ?? name); }
  }, true);
  addEventListener("pointerdown", (e) => {
    if (!e.isTrusted) return;
    if (!saving && e.target !== host && target(e) !== box) close();
    if (target(e) === current()) { asked = 0; nssFields.done = false; consider(target(e)); }  // a click in the box that is already in use opens it again
  }, true);
  addEventListener("keydown", (e) => {
    if (!e.isTrusted) return;
    if (e.key === "Enter" && target(e) instanceof HTMLInputElement) sending(target(e));
    if (!host || saving) return;
    if (e.key === "Escape") { close(); e.stopPropagation(); }
    else if (e.key === "ArrowDown") { host.focusFrame(); e.preventDefault(); }
    else if (e.key === "Tab" || e.key === "Enter") close();
  }, true);
  addEventListener("input", (e) => { if (e.isTrusted && target(e) === box) close(); }, true);          // typing by hand: out of the way
  addEventListener("focus", (e) => { if (e.target === window && !host) { asked = 0; consider(current()); } });      // back from unlocking NSS
  addEventListener("scroll", place, { capture: true, passive: true });
  addEventListener("resize", place);
  addEventListener("pagehide", close);

  chrome.runtime.onMessage.addListener((m, sender) => {               // only the extension itself can send these
    if (sender.id !== chrome.runtime.id || !host) return;
    if (m.op === "size") { host.style.height = `${Math.min(Math.max(Number(m.height) || 0, 40), 400)}px`; place(); }
    else if (m.op === "close") { if (m.height === -1) dismissed = true; const f = box; close(); if (dismissed) f?.focus(); }
  });

  offer(3);                                                           // the page after a login
  auto();
  consider(current());                                                // the box may already be in use when the page opens
})();
