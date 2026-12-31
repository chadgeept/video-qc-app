"""What the Windows and Mac builds have in common."""

import hashlib
import re
import shutil
import sys
from pathlib import Path

# The packaging tool adds these by itself, and the app doesn't use them. Qt's Virtual
# Keyboard is only free under the GPL, unlike the rest of Qt. It is what needs Quick and Qml.
NOT_USED = re.compile(
    r"(lib)?(Qt6?(VirtualKeyboard|Quick|Qml|Pdf)|qtvirtualkeyboardplugin|qpdf).*")

# OpenSSL keeps connections to the internet secret, and the app never goes online. On
# Windows the packaging tool finds Qt's plug-in for it, and then copies whatever OpenSSL
# files the PC that makes the build happens to have. Those can be old, and from anyone.
OPENSSL = re.compile(r"(libssl|libcrypto)-.*\.dll|qopensslbackend.*", re.IGNORECASE)

# Modules of Python that the app never uses. Leaving these out also leaves out
# Python's own copy of OpenSSL.
UNUSED_MODULES = ("ssl", "_ssl", "_hashlib", "tkinter", "sqlite3", "readline", "curses")


def remove_unused_qt(app: Path) -> None:
    """Take out the parts of Qt that the app doesn't use."""
    found = [path for path in app.rglob("*") if NOT_USED.fullmatch(path.name)]
    if not any("VirtualKeyboard" in path.name for path in found):
        raise SystemExit("Qt's Virtual Keyboard was not where it used to be. Check that "
                         "it isn't in the app, then update packaging/shared.py.")
    for path in found:
        if path.is_symlink() or path.is_file():
            path.unlink()
        elif path.is_dir():  # not already gone with the folder it was in
            shutil.rmtree(path)


def remove_openssl(app: Path) -> None:
    """Take out every copy of OpenSSL, and the Qt plug-in that would use it."""
    for path in app.rglob("*"):
        if path.is_file() and OPENSSL.fullmatch(path.name):
            path.unlink()


def fingerprint(files: list[Path]) -> str:
    """One SHA-256 for a set of files. It changes if any name or any byte does."""
    total = hashlib.sha256()
    for file in sorted(files, key=lambda file: file.name):
        total.update(f"{file.name} {hashlib.sha256(file.read_bytes()).hexdigest()}\n"
                     .encode())
    return total.hexdigest()


def read_me_for(file: Path, version: str) -> str:
    """The words of a "Read me first" file, with the version in its heading."""
    words = file.read_text(encoding="utf-8")
    if not words.startswith("VIDEO QC - "):
        raise SystemExit(f"{file} no longer starts with its heading. Update "
                         "packaging/shared.py to match.")
    return words.replace("VIDEO QC - ", f"VIDEO QC {version} - ", 1)


def copy_python_license(folder: Path) -> None:
    """Python's license has to go with every copy of it."""
    root = Path(sys.base_prefix)
    places = [root / "LICENSE.txt",
              root / f"lib/python{sys.version_info.major}.{sys.version_info.minor}/LICENSE.txt"]
    file = next((place for place in places if place.is_file()), None)
    if file is None:
        raise SystemExit(f"Python's license was not found in {root}.")
    shutil.copy(file, folder / "Python.txt")
