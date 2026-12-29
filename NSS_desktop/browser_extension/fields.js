// Finds the login boxes of a page and fills them. It runs in the extension's own isolated world: the page's scripts
// cannot see it or what is passed to it.
globalThis.nssFields ??= (() => {
  const auto = (e) => (e.getAttribute("autocomplete") || "").toLowerCase();
  const words = (e) => `${e.name} ${e.id} ${e.placeholder} ${e.getAttribute("aria-label") || ""}`;
  const usable = (e) => {
    if (e.disabled || e.readOnly) return false;
    const r = e.getBoundingClientRect(), s = getComputedStyle(e);
    return r.width > 20 && r.height > 8 && s.visibility !== "hidden" && s.display !== "none" && Number(s.opacity) > 0.1;
  };
  // boxes in the order of the page, also inside open web components
  const boxes = (root = document, out = [], depth = 0) => {
    for (const e of root.querySelectorAll("*")) {
      if (e instanceof HTMLInputElement) { if (usable(e)) out.push(e); } else if (e.shadowRoot && depth < 6) boxes(e.shadowRoot, out, depth + 1);
    }
    return out;
  };
  // never a "new password" or one-time code box: those belong to sign-up, change-password and second-step forms
  const isPassword = (e) => e.type === "password" && !/new-password|one-time-code/.test(auto(e));
  const isText = (e) => ["text", "email", "tel"].includes(e.type) && !/one-time-code|new-password/.test(auto(e));
  const looksLikeUser = (e) => /username|email/.test(auto(e)) || e.type === "email" || /user|e-?mail|login|account|utente/i.test(words(e));

  /** The login boxes that belong together with `near` (the box in use), or the first ones of the page. */
  function find(near) {
    const all = boxes(), signUp = (e) => all.some((x) => x.type === "password" && x.form === e.form && /new-password/.test(auto(x)));
    const passwords = all.filter((e) => isPassword(e) && !signUp(e));
    const form = near?.isConnected ? near.form : undefined;
    const pw = (near && passwords.includes(near) ? near : null) ?? (form ? passwords.find((e) => e.form === form) : null)
      ?? passwords.find((e) => /current-password/.test(auto(e))) ?? passwords[0] ?? null;
    let name = null;
    if (pw) {
      const before = all.slice(0, all.indexOf(pw)).filter((e) => isText(e) && e.form === pw.form);
      name = before.filter(looksLikeUser).pop() ?? before.pop() ?? null;
    } else {                                                          // first step of a two-step login
      const loginPage = /log-?in|sign-?in|acced|auth|account/i.test(location.pathname + location.hostname);
      name = all.filter((e) => isText(e) && !signUp(e)).find((e) => /username/.test(auto(e)) || (looksLikeUser(e) && (loginPage || /user|login|utente/i.test(words(e))))) ?? null;
    }
    return { name, pw };
  }

  function type(e, value) {
    e.focus();
    Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, "value").set.call(e, value);
    e.dispatchEvent(new Event("input", { bubbles: true, composed: true }));
    e.dispatchEvent(new Event("change", { bubbles: true }));
  }

  return {
    near: null,                                                       // the box where the suggestions were opened
    done: false,                                                      // true after filling in
    find,
    /** What the person typed in a form that is being sent: the user name and the password (the new one, in a sign-up form). */
    typed(near) {
      const all = boxes(), form = near?.form ?? null, mine = all.filter((e) => e.form === form);
      const pw = mine.filter((e) => e.type === "password" && e.value && !/one-time-code/.test(auto(e)));
      const pass = pw.find((e) => /new-password/.test(auto(e))) ?? (pw.length > 1 ? pw[1] : pw[0]) ?? null;
      const texts = (pw[0] ? mine.slice(0, mine.indexOf(pw[0])) : mine).filter((e) => isText(e) && e.value);
      const user = texts.filter(looksLikeUser).pop() ?? (pw[0] ? texts.pop() : null) ?? null;
      return { user: user?.value ?? "", pass: pass?.value ?? "" };
    },
    hasPassword: () => boxes().some((e) => e.type === "password"),
    /** Fills in the login; never presses the button. "moved": the page is no longer the website the login is for. */
    fill(origin, user, pass) {
      if (location.origin !== origin || location.protocol !== "https:") return { moved: true };
      let { name, pw } = find(this.near);
      if (!name && !pw) name = this.near?.isConnected && isText(this.near) ? this.near : null;
      this.done = !!((name && user) || pw);
      if (name && user) type(name, user);
      if (pw) type(pw, pass);
      return { user: !!(name && user), pass: !!pw };
    },
  };
})();
