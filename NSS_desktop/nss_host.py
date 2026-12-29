"""The small program the browser starts to talk to NSS ("native messaging host"). Standard library only.

browser extension  <-- stdin / stdout -->  this program  <-- private pipe on this computer -->  NSS (browser_link.py)

It keeps nothing and decides nothing: it passes messages on. No network: the pipe is a Unix socket on Linux and macOS and
a named pipe on Windows. Its random address and key are written by NSS, at every start, in a folder only you can open.
"""
import json
import os
import struct
import sys
from multiprocessing import AuthenticationError
from multiprocessing.connection import Client
from pathlib import Path

MAX_IN, MAX_OUT = 16_384, 900_000                   # bytes; browsers refuse answers over 1 MB


def bridge_dir() -> Path:
    if os.environ.get("NSS_BRIDGE_DIR"):            # for tests
        return Path(os.environ["NSS_BRIDGE_DIR"])
    if os.name == "nt":
        return Path(os.environ.get("APPDATA", Path.home())) / "NSS" / "browser"
    return Path.home() / ".nss" / "browser"


def connect():
    """A connection to the running NSS, or None. Both sides prove that they know the key."""
    try:
        info = json.loads((bridge_dir() / "link.json").read_text("utf-8"))
        return Client(info["address"], authkey=bytes.fromhex(info["key"]))
    except (OSError, ValueError, KeyError, TypeError, EOFError, AuthenticationError):
        return None


def main():
    src, dst, conn = sys.stdin.buffer, sys.stdout.buffer, None
    while True:
        head = src.read(4)
        if len(head) < 4:
            return                                  # the browser closed the popup
        size = struct.unpack("=I", head)[0]
        if size > MAX_IN:
            return
        msg = src.read(size)
        conn = conn or connect()
        out = b'{"ok":false,"error":"not_running"}'
        if conn:
            try:
                conn.send_bytes(msg)
                out = conn.recv_bytes(MAX_OUT)
            except (OSError, EOFError):
                conn = None
        dst.write(struct.pack("=I", len(out)) + out)
        dst.flush()


if __name__ == "__main__":
    main()
