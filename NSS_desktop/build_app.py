"""Builds the NSS program and puts it where you want. Started by build.bat (Windows) and build.sh (Linux).

It asks for a folder, runs PyInstaller with NSS.spec, then moves the result there as a folder called NSS. A folder that
holds anything else than an older NSS program is never touched.
"""
import os
import shutil
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
BUILT = HERE / "dist" / "NSS"
EXE = "NSS.exe" if os.name == "nt" else "NSS"
PROGRAM = (EXE, "NSS-browser.exe" if os.name == "nt" else "NSS-browser", "_internal")      # all that a build contains


def ask(question):
    try:
        return input(question).strip()
    except EOFError:                                              # no keyboard: the default answer
        return ""


def target_for(text):
    """The folder of the program for what the user typed; ValueError with the reason if it cannot be used."""
    text = text.strip().strip("\"'")
    if not text:
        return BUILT
    folder = Path(os.path.expandvars(text)).expanduser()
    if not folder.is_absolute():
        raise ValueError("Write the whole path, for example " + (r"C:\Programs" if os.name == "nt" else "~/apps"))
    folder = folder.resolve()
    target = folder if folder.name.lower() == "nss" else folder / "NSS"
    if target == BUILT:
        return BUILT
    if any(d == target or d in target.parents for d in (HERE / "dist", HERE / "build")):
        raise ValueError("That folder is emptied at every build. Choose another one.")
    if target.exists() and not target.is_dir():
        raise ValueError(f"{target} is a file. Choose another folder.")
    if target.is_dir() and any(target.iterdir()) and not all((target / n).exists() for n in (EXE, "_internal")):
        raise ValueError(f"{target} already exists and holds other files. Choose another folder.")
    try:                                                          # better now than after minutes of work
        target.parent.mkdir(parents=True, exist_ok=True)
        probe = target.parent / ".nss-write-test"
        probe.touch()
        probe.unlink()
    except OSError:
        raise ValueError(f"NSS cannot write in {target.parent}. Choose another folder.") from None
    return target


def choose():
    print("Where do you want to save the program? NSS makes a folder called NSS there.")
    print(f"Write a folder, or just press Enter for {BUILT.parent}")
    while True:
        try:
            target = target_for(ask("Folder: "))
        except ValueError as e:
            print(e)
            continue
        if target != BUILT and (target / EXE).exists() and ask(f"There is already an NSS program in {target}. Replace it? (y/n) ").lower() not in ("y", "yes", "s", "si", "sì"):
            continue
        return target


def put(target):
    """Moves the new program to target. Only the files of an older program are replaced."""
    fresh = target.parent / "NSS.new"
    if fresh.exists():
        raise OSError(f"{fresh} already exists. Move it away and try again.")
    shutil.move(BUILT, fresh)
    target.mkdir(exist_ok=True)
    for name in PROGRAM:
        old = target / name
        if old.is_dir():
            shutil.rmtree(old)
        else:
            old.unlink(missing_ok=True)
        shutil.move(fresh / name, old)
    fresh.rmdir()


def main():
    target = choose()
    print(f"\nThe program will be in {target}\nBuilding: it takes a few minutes.\n", flush=True)
    if subprocess.run([sys.executable, "-m", "PyInstaller", "--noconfirm", "--clean", "NSS.spec"], cwd=HERE).returncode:
        return 1
    if target != BUILT:
        try:
            put(target)
        except OSError as e:
            print(f"\nThe program was built, but not moved: {e}\nIf NSS is open, close it and try again.")
            return 1
    print(f"\nDone. Open {target / EXE}\nYou can move the program later: always move the whole NSS folder.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
