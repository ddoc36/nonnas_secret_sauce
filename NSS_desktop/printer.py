"""Prints a few lines of text without leaving them anywhere: no temporary file, no browser. Used for the recovery codes.

Windows: the system's print window, then straight to the printer. macOS and Linux: the default printer, through "lp".
"""
import os
import shutil
import subprocess


class NoPrinter(Exception):
    pass


def default_name() -> str:
    """macOS and Linux: the name of the default printer; NoPrinter if there is none."""
    try:
        out = subprocess.run(["lpstat", "-d"], capture_output=True, text=True, timeout=10, env={**os.environ, "LC_ALL": "C"}).stdout
    except (OSError, subprocess.SubprocessError):
        out = ""
    if ":" not in out or not shutil.which("lp"):
        raise NoPrinter
    return out.split(":", 1)[1].strip()


def print_lines(title, lines, owner=0) -> bool:
    """True: sent to the printer. False: the person cancelled. Raises NoPrinter or OSError. Slow: call it from a thread."""
    if os.name == "nt":
        dc = _ask(owner)
        return bool(dc) and _draw(dc, title, lines)
    try:
        done = subprocess.run(["lp", "-t", "NSS"], input="\n".join([title, "", *lines, ""]), text=True, capture_output=True, timeout=60)
    except subprocess.SubprocessError as e:
        raise OSError(str(e)) from e
    if done.returncode:
        raise OSError(done.stderr.strip() or "lp")
    return True


if os.name == "nt":
    import ctypes
    from ctypes import wintypes as w

    _gdi, _dlg = ctypes.WinDLL("gdi32", use_last_error=True), ctypes.WinDLL("comdlg32")
    _kernel = ctypes.WinDLL("kernel32")

    class _PRINTDLG(ctypes.Structure):
        if ctypes.sizeof(ctypes.c_void_p) == 4:
            _pack_ = 1
        _fields_ = [("size", w.DWORD), ("owner", w.HWND), ("mode", w.HGLOBAL), ("names", w.HGLOBAL), ("dc", w.HDC), ("flags", w.DWORD),
                    ("first", w.WORD), ("last", w.WORD), ("low", w.WORD), ("high", w.WORD), ("copies", w.WORD), ("instance", w.HINSTANCE),
                    ("data", w.LPARAM), ("hook", ctypes.c_void_p), ("setup_hook", ctypes.c_void_p), ("template", w.LPCWSTR),
                    ("setup_template", w.LPCWSTR), ("h_template", w.HGLOBAL), ("h_setup", w.HGLOBAL)]

    class _DOCINFO(ctypes.Structure):
        _fields_ = [("size", ctypes.c_int), ("name", w.LPCWSTR), ("output", w.LPCWSTR), ("datatype", w.LPCWSTR), ("type", w.DWORD)]

    _dlg.PrintDlgW.argtypes, _dlg.PrintDlgW.restype = [ctypes.POINTER(_PRINTDLG)], w.BOOL
    _kernel.GlobalFree.argtypes, _kernel.GlobalFree.restype = [w.HGLOBAL], w.HGLOBAL
    _gdi.GetDeviceCaps.argtypes = [w.HDC, ctypes.c_int]
    _gdi.CreateFontW.argtypes, _gdi.CreateFontW.restype = [ctypes.c_int] * 5 + [w.DWORD] * 8 + [w.LPCWSTR], w.HFONT
    _gdi.SelectObject.argtypes, _gdi.SelectObject.restype = [w.HDC, w.HGDIOBJ], w.HGDIOBJ
    _gdi.DeleteObject.argtypes = [w.HGDIOBJ]
    _gdi.TextOutW.argtypes = [w.HDC, ctypes.c_int, ctypes.c_int, w.LPCWSTR, ctypes.c_int]
    _gdi.StartDocW.argtypes = [w.HDC, ctypes.POINTER(_DOCINFO)]
    for _f in ("StartPage", "EndPage", "EndDoc", "AbortDoc", "DeleteDC"):
        getattr(_gdi, _f).argtypes = [w.HDC]

    def _ask(owner):
        """The print window of Windows. Returns the chosen printer, ready to draw on, or None."""
        d = _PRINTDLG()
        d.size, d.owner, d.copies = ctypes.sizeof(d), owner or None, 1
        d.flags = 0x100 | 0x4 | 0x8 | 0x40000 | 0x100000      # give a DC; no selection, no pages; the driver makes the copies; no "print to file"
        ok = _dlg.PrintDlgW(ctypes.byref(d))
        for h in (d.mode, d.names):
            if h:
                _kernel.GlobalFree(h)
        if ok:
            return d.dc
        error = _dlg.CommDlgExtendedError()
        if error in (0x1008, 0x1009):                            # no default printer, no printers
            raise NoPrinter
        if error:
            raise OSError(f"PrintDlg {error:#x}")
        return None

    def _draw(dc, title, lines, output=None):
        """One page. output: a file for the drivers that make one (only for the tests)."""
        dpi = _gdi.GetDeviceCaps(dc, 90)                          # LOGPIXELSY
        fonts = [_gdi.CreateFontW(-dpi * pt // 72, 0, 0, 0, weight, 0, 0, 0, 1, 0, 0, 0, 0, face) for pt, weight, face in
                 ((18, 700, "Segoe UI"), (13, 400, "Consolas"))]
        first = None
        try:
            if _gdi.StartDocW(dc, ctypes.byref(_DOCINFO(ctypes.sizeof(_DOCINFO), "NSS", output, None, 0))) <= 0:
                error = ctypes.get_last_error()
                if error == 1223:                                 # cancelled in the driver's own window
                    return False
                raise OSError(f"StartDoc {error}")
            y = dpi * 3 // 4
            good = _gdi.StartPage(dc) > 0
            for n, line in enumerate([title, *lines]):
                old = _gdi.SelectObject(dc, fonts[min(n, 1)])
                first = first or old
                good = bool(_gdi.TextOutW(dc, dpi * 3 // 4, y, line, len(line))) and good
                y += dpi * (45 if n == 0 else 28) // 72
            if not (good and _gdi.EndPage(dc) > 0 and _gdi.EndDoc(dc) > 0):
                _gdi.AbortDoc(dc)
                raise OSError("print")
            return True
        finally:
            if first:
                _gdi.SelectObject(dc, first)
            for f in fonts:
                _gdi.DeleteObject(f)
            _gdi.DeleteDC(dc)
