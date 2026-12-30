"""Short movements for the window, 120 to 280 ms. Off when the system asks for no animations."""
import ctypes
import functools
import os
import subprocess
import time
from tkinter import TclError


@functools.lru_cache(maxsize=1)
def allowed() -> bool:
    """Windows: Settings > Accessibility > Visual effects. Linux: the "animations" setting of GNOME, if there is one."""
    try:
        if os.name == "nt":
            on = ctypes.c_int(1)
            ctypes.windll.user32.SystemParametersInfoW(0x1042, 0, ctypes.byref(on), 0)      # SPI_GETCLIENTAREAANIMATION
            return bool(on.value)
        out = subprocess.run(["gsettings", "get", "org.gnome.desktop.interface", "enable-animations"], capture_output=True, text=True, timeout=1).stdout
        return out.strip() != "false"
    except (OSError, AttributeError, subprocess.SubprocessError):
        return True


def ease(p: float) -> float:
    """Quick at the start, soft at the end."""
    return 1 - (1 - min(1.0, max(0.0, p))) ** 3


def run(widget, ms, step, done=None):
    """Calls step(milliseconds) until ms have passed, then done(). Returns stop(finish): with finish, the last step is drawn at once."""
    state = {"job": None, "over": False}
    start = time.perf_counter()

    def end():
        state["over"] = True
        try:
            step(ms)
        except TclError:                                     # the widget is gone
            return
        if done:
            done()

    def tick():
        now = (time.perf_counter() - start) * 1000
        if now >= ms or not allowed():
            return end()
        try:
            step(now)
            state["job"] = widget.after(12, tick)
        except TclError:
            state["over"] = True

    def stop(finish=False):
        if state["over"]:
            return
        state["over"] = True
        try:
            if state["job"]:
                widget.after_cancel(state["job"])
        except TclError:
            return
        if finish:
            end()
    tick()
    return stop
