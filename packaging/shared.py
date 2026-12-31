"""What the Windows and Mac builds have in common."""

import re
import shutil
import sys
from pathlib import Path

# The packaging tool adds these by itself, and the app doesn't use them. Qt's Virtual
# Keyboard is only free under the GPL, unlike the rest of Qt. It is what needs Quick and Qml.
NOT_USED = re.compile(
    r"(lib)?(Qt6?(VirtualKeyboard|Quick|Qml|Pdf)|qtvirtualkeyboardplugin|qpdf).*")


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


def copy_python_license(folder: Path) -> None:
    """Python's license has to go with every copy of it."""
    root = Path(sys.base_prefix)
    places = [root / "LICENSE.txt",
              root / f"lib/python{sys.version_info.major}.{sys.version_info.minor}/LICENSE.txt"]
    file = next((place for place in places if place.is_file()), None)
    if file is None:
        raise SystemExit(f"Python's license was not found in {root}.")
    shutil.copy(file, folder / "Python.txt")
