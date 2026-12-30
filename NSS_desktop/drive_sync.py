"""Keeps the open vault equal to the copy on Google Drive. The network runs in a thread; the vault is touched only on the window's
thread (tick), so nothing else in NSS has to know about threads.

A round: is the file on Drive still the one we saw last (a small question, every few seconds)? If not, download it and put it
together with this vault (sync.merge). Then, if this vault has something that the file lacks, upload the result. If two devices
write at the same moment, the one that was overwritten sees it at its next round and writes again: nothing is lost, because every
device keeps its own accounts.
"""
import threading
import time

import vault as vt
from gdrive import Drive, DriveError

FAST, SLOW, IDLE_AFTER = 4, 30, 120              # seconds between two rounds: while NSS is being used, and otherwise
FIND_AGAIN = 60                                  # two devices may have created a file at the same moment: both must end on the oldest
RETRY = 20                                       # after a round without network


class DriveSync:
    """status: off, ok, working, offline, auth (sign in again), other_vault (its password is needed), server."""

    def __init__(self, get_vault, on_change, idle, auto=lambda: True, make=Drive):
        self.get_vault, self.on_change, self.idle, self.auto, self.make = get_vault, on_change, idle, auto, make
        self.reset()

    def reset(self):
        self.status, self.next, self.last_ok, self.found_at = "off", 0.0, 0.0, 0.0
        self.drive = self.file = self._box = self._vault = None
        self.md5, self.remote, self.other_text, self.now, self._thread = "", None, "", False, None

    @property
    def info(self) -> dict:
        v = self.get_vault()
        d = v.data.get("drive") if v else None
        return d if isinstance(d, dict) and isinstance(d.get("token"), str) else {}

    def soon(self):
        """Something changed here: do not wait for the next round."""
        self.next = min(self.next, time.time() + 0.4)

    def sync_now(self):
        """The button, for who turned the automatic sync off."""
        self.now, self.next = True, 0.0

    def tick(self):
        """Called about twice a second by the window."""
        v = self.get_vault()
        if v is not self._vault or not self.info:             # locked, another vault, or disconnected: forget everything
            if self.status != "off" or v is not self._vault:
                self.reset()
                self._vault = v
            if not self.info:
                return
        if self._box is not None:
            if "out" in self._box:
                box, self._box = self._box, None
                box["then"](box["out"])
            return
        if self.status == "other_vault" or self.status == "auth" or time.time() < self.next:
            return
        if not self.auto() and not self.now and self.last_ok:      # by hand only (but always once, after unlocking)
            return
        if self.drive is None:
            self.drive, self.status = self.make(self.info["token"]), "working"
        if time.time() - self.found_at > FIND_AGAIN:
            self.file, self.found_at = None, time.time()
        file, md5, drive = self.file, self.md5, self.drive

        def look():
            f = file or drive.find()
            if not f:
                return None, "", None
            now = drive.stamp(f["id"])
            return f, now, drive.read(f["id"]) if now != md5 or not now else None
        self._run(look, self._looked)

    def _run(self, work, then):
        box = self._box = {"then": lambda out: self._done(out, then)}

        def go():
            try:
                box["out"] = ("ok", work())
            except DriveError as e:
                box["out"] = ("error", e.kind)
            except Exception:                                    # never leave a round hanging
                box["out"] = ("error", "server")
        self._thread = threading.Thread(target=go, daemon=True)
        self._thread.start()

    def _done(self, out, then):
        kind, value = out
        if kind == "ok":
            return then(value)
        if value == "gone":                                    # deleted from Drive: look again, it will be created again
            self.file, self.md5, self.remote, self.next = None, "", None, time.time() + 1
            return
        self._set({"offline": "offline", "auth": "auth", "setup": "auth"}.get(value, "server"))
        self.next = time.time() + RETRY

    def _set(self, status):
        old, self.status = self.status, status
        if old != status:
            self.on_change(False)

    def _finished(self):
        self.last_ok, self.now = time.time(), False
        self.next = self.last_ok + (FAST if self.idle() < IDLE_AFTER else SLOW)
        self._set("ok")

    def _looked(self, value):
        self.file, md5, text = value
        if not self.file:
            self.remote = None
        v, changed = self._vault, False
        if text is not None:
            try:
                changed, _ = v.merge_text(text)
            except vt.BadCredentials:
                self.other_text = text
                return self._set("other_vault")
            except vt.VaultError:                              # a damaged file: never write over what we cannot read
                self.next = time.time() + RETRY
                return self._set("server")
            self.md5, self.remote = md5, vt.sync_state_of(text, v.key)
            if changed:
                try:
                    v.save()
                except OSError:
                    self.md5, self.next = "", time.time() + RETRY
                    return self._set("server")
                self.on_change(True)
        if self.file and v.sync_state() == self.remote:
            return self._finished()
        body, sent, drive, file = v.sync_text(), v.sync_state(), self.drive, self.file

        def upload():
            return drive.create(body) if not file else {"id": file["id"], "md5": drive.write(file["id"], body)}

        def uploaded(f):
            self.file, self.md5, self.remote = f, f["md5"], sent
            self._finished()
            if not file:                                        # just created: look at once if there is an older one
                self.found_at = 0.0
            if self._vault.sync_state() != sent:                # changed while it was being sent
                self.soon()
        self._run(upload, uploaded)

    def join(self, password: str, code: str) -> bool:
        """The file on Drive belongs to another vault: opened with its password and a code of its Authenticator, this vault joins it."""
        other = vt.Vault.open_text(self.other_text, password)
        step = other.totp_step(code)
        if not step:
            return False
        other.data["last_step"] = step                         # that code is used up
        self._vault.adopt(other)
        self._vault.save()
        self.other_text, self.md5, self.status, self.next = "", "", "working", 0.0
        self.on_change(True)
        return True

    def disconnect(self, delete=False):
        """Forgets the account on this computer. With delete, also erases the file on Drive and tells Google to forget NSS: that stops
        every other device too, otherwise the first one that is on would put the file back."""
        drive, v = self.drive or self.make(self.info["token"]), self._vault or self.get_vault()
        v.data.pop("drive", None)
        v.save()
        running = self._thread
        self.reset()
        self._vault = v
        result = {}

        def bye():
            if running:
                running.join(60)                                # an upload that is under way must not put the file back
            try:
                for _ in range(20 if delete else 0):
                    f = drive.find()
                    if not f:
                        break
                    drive.delete(f["id"])
                result["ok"] = True
            except DriveError as e:
                result["ok"] = e.kind == "gone"
            if delete:
                try:
                    drive.revoke()
                except DriveError:
                    pass
        th = threading.Thread(target=bye, daemon=True)
        th.start()
        return th, result
