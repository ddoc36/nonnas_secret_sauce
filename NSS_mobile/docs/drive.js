/* Keeps the open vault equal to the copy on Google Drive: the same rules as drive_sync.py of the desktop app. The network is not here:
   this page has none. call(op, id, text) asks the Android app (Drive.java), which only ever sees the encrypted text.
   status: off, ok, working, offline, auth (sign in again), other_vault (its password is needed), server. */
import { BadCredentials, Vault, VaultError } from "./vault.js";

const FAST = 4000, SLOW = 30000, IDLE_AFTER = 120000, FIND_AGAIN = 60000, RETRY = 20000;       // milliseconds

export class DriveError extends Error {
  constructor(kind) { super(kind); this.kind = kind; }
}

export class DriveSync {
  /** getVault(): the open vault or null. on(): is an account connected? changed(accounts): something new to show. */
  constructor({ getVault, call, on, changed, idle, auto = () => true, before = async () => {} }) {
    Object.assign(this, { getVault, call, on, changed, idle, auto, before });
    this.reset();
  }
  reset() {
    this.round = (this.round ?? 0) + 1;                    // answers of an older round are ignored
    Object.assign(this, { status: "off", next: 0, lastOk: 0, foundAt: 0, vault: null, file: null, md5: "", remote: null, otherText: "", now: false, busy: false });
  }
  soon() { this.next = Math.min(this.next, Date.now() + 400); }
  syncNow() { this.now = true; this.next = 0; }
  _set(status) { const old = this.status; this.status = status; if (old !== status) this.changed(false); }

  /** Called about twice a second. */
  async tick() {
    const v = this.getVault();
    if (v !== this.vault || !v || !this.on()) {
      if (this.status !== "off" || v !== this.vault) { this.reset(); this.vault = v; }
      if (!v || !this.on()) return;
    }
    if (this.busy || this.leaving || this.status === "other_vault" || this.status === "auth" || Date.now() < this.next) return;
    if (!this.auto() && !this.now && this.lastOk) return;
    const round = this.round, live = () => round === this.round && this.getVault() === v;
    this.busy = true;
    try { await this._go(v, live); }
    catch (e) {
      if (!live()) return;
      if (e instanceof DriveError && e.kind === "gone") Object.assign(this, { file: null, md5: "", remote: null, next: Date.now() + 1000 });
      else {
        this.next = Date.now() + RETRY;
        this._set({ offline: "offline", auth: "auth", setup: "auth" }[e.kind] ?? "server");
      }
    } finally { if (round === this.round) this.busy = false; }
  }

  async _go(v, live) {
    if (this.status === "off") this.status = "working";
    if (Date.now() - this.foundAt > FIND_AGAIN) { this.file = null; this.foundAt = Date.now(); }
    await this.before();
    const file = this.file ?? await this.call("find");
    let md5 = "", text = null;
    if (file) {
      md5 = await this.call("stamp", file.id);
      if (md5 !== this.md5 || !md5) text = await this.call("read", file.id);
    }
    if (!live()) return;
    this.file = file;
    if (!file) this.remote = null;
    if (text !== null) {
      let r;
      try { r = await v.mergeText(text); }
      catch (e) {
        if (!live()) return;
        if (e instanceof BadCredentials) { this.otherText = text; return this._set("other_vault"); }
        if (!(e instanceof VaultError)) throw e;
        this.next = Date.now() + RETRY;                      // a damaged file: never write over what we cannot read
        return this._set("server");
      }
      if (!live()) return;
      if (r.changed) await v.save();
      if (!live()) return;
      this.md5 = md5;
      this.remote = r.remote;
      if (r.changed) this.changed(true);
    }
    if (!file || v.syncState() !== this.remote) {
      const sent = v.syncState(), body = await v.syncText();
      const f = file ? { id: file.id, md5: await this.call("write", file.id, body) } : await this.call("create", "", body);
      if (!live()) return;
      Object.assign(this, { file: f, md5: f.md5, remote: sent });
      if (!file) this.foundAt = 0;                           // just created: look at once if there is an older one
    }
    this.lastOk = Date.now();
    this.now = false;
    this.next = this.lastOk + (this.idle() < IDLE_AFTER ? FAST : SLOW);
    if (v.syncState() !== this.remote) this.soon();
    this._set("ok");
  }

  /** The file on Drive belongs to another vault: opened with its password and a code of its Authenticator, this vault joins it. */
  async join(password, code) {
    const v = this.vault, other = await Vault.open(this.otherText, password, async () => {}), step = await other.totpStep(code);
    if (!step || this.getVault() !== v) return false;
    other.data.last_step = step;                             // that code is used up
    await v.adopt(other);
    await v.save();
    Object.assign(this, { otherText: "", md5: "", status: "working", next: 0 });
    this.changed(true);
    return true;
  }

  /** Forgets the account on this phone. With remove, also erases the file on Drive and tells Google to forget NSS: that stops every
   *  other device too, otherwise the first one that is on would put the file back. False: the file could not be deleted. */
  async disconnect(remove = false) {
    this.leaving = true;
    let ok = true;
    try {
      while (this.busy) await new Promise((r) => setTimeout(r, 100));      // an upload under way must not put the file back
      if (remove) {
        for (let i = 0, f; i < 20 && (f = await this.call("find")); i++) await this.call("delete", f.id);
        await this.call("revoke");
      }
    } catch { ok = false; }
    try { await this.call("forget"); } catch { /* nothing to do */ }
    this.leaving = false;
    this.reset();
    return ok;
  }
}
