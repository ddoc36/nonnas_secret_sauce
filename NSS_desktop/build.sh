#!/usr/bin/env bash
# NSS - builds the Linux program with PyInstaller. Run it with:  bash build.sh
# It asks where to save the program.
set -euo pipefail
cd "$(dirname "$0")"
echo "=== NSS: building the Linux program ==="
echo

if ! python3 -c 'import sys, tkinter, venv, ensurepip; sys.exit(sys.version_info < (3, 10))' 2>/dev/null || ! command -v objdump >/dev/null; then
  echo "NSS needs Python 3.10 or newer and a few system packages. On Ubuntu and Debian:"
  echo "  sudo apt install python3-tk python3-venv python3-dev binutils"
  exit 1
fi

[ -x venv/bin/python ] && venv/bin/python -c 'import pip' 2>/dev/null || python3 -m venv venv
echo "Getting the parts NSS needs from the internet..."
venv/bin/python -m pip install --quiet --upgrade pip
venv/bin/python -m pip install --quiet -r requirements.txt pyinstaller

echo
venv/bin/python build_app.py
