"""Builds the Windows app that needs no setup, and zips it.

    python packaging/build_windows.py --ffmpeg <the unzipped FFmpeg folder>

It has to be the FFmpeg copy that packaging/licenses/About.txt describes, because
that file tells people which version they have and where its source code is.
Builds are large, so they go in your home folder and not in the project.
"""

import argparse
import hashlib
import os
import platform
import shutil
import subprocess
from pathlib import Path

import PyInstaller.__main__
import PySide6
from PySide6.QtGui import QGuiApplication

from shared import (
    UNUSED_MODULES, copy_python_license, fingerprint, read_me_for, remove_openssl,
    remove_unused_qt,
)
from video_qc import __version__
from video_qc.ui.icon import windows_icon

PROJECT = Path(__file__).resolve().parent.parent
APP = "Video QC"
LICENSES = PROJECT / "packaging/licenses"
# These are also named in licenses/About.txt.
FFMPEG_VERSION = "n9.1-7-gb19b76de55"
# Of the FFmpeg files that go in the app. Two downloads can have the same version and
# still differ, and only this one has been tested.
FFMPEG_FILES = "c03bbb4b44c80a57d09d48f7f4a33ae9e303a2b98bbd4ec5af6b78c89161d5bb"
QT_VERSION = "6.12.1"
PYTHON_VERSION = "3.13.17"


def build(ffmpeg: Path, out: Path) -> Path:
    """Return the finished zip."""
    using = {"Qt": (PySide6.__version__, QT_VERSION),
             "Python": (platform.python_version(), PYTHON_VERSION)}
    for name, (found, expected) in using.items():
        if found != expected:
            raise SystemExit(f"Expected {name} {expected}, not {found}. To use another "
                             "one, update this script and packaging/licenses/About.txt.")
    programs = [ffmpeg / "bin" / f"{name}.exe" for name in ("ffmpeg", "ffprobe")]
    libraries = sorted((ffmpeg / "bin").glob("*.dll"))  # only some copies have these
    needed = [*programs, *libraries]
    for file in programs:
        if not file.is_file():
            raise SystemExit(f"Missing from the FFmpeg folder: {file}")
    check_ffmpeg(programs[0])
    if fingerprint(needed) != FFMPEG_FILES:
        raise SystemExit("These are not the FFmpeg files that were tested. Download "
                         "the copy that the README links to, and unzip it again.")

    icon = draw_icon_file(out / "work")
    options = [
        "--name", APP,
        "--icon", str(icon),
        "--version-file", str(write_version_file(out / "work")),
        "--windowed",
        "--noconfirm",
        "--noupx",  # a squeezed program is what virus scanners distrust most
        "--log-level", "WARN",
        "--paths", str(PROJECT / "src"),
        "--distpath", str(out),
        "--workpath", str(out / "work"),
        "--specpath", str(out / "work"),
    ]
    for name in UNUSED_MODULES:
        options += ["--exclude-module", name]
    PyInstaller.__main__.run([str(PROJECT / "src/video_qc/ui/app.py"), *options])

    folder = out / APP
    remove_unused_qt(folder)
    remove_openssl(folder)
    inside = folder / "_internal" / "ffmpeg"
    inside.mkdir()
    for file in needed:
        shutil.copy2(file, inside)
    (folder / "Read me first.txt").write_text(
        read_me_for(PROJECT / "packaging/Read me first.txt", __version__),
        encoding="utf-8")
    shutil.copytree(LICENSES, folder / "Licenses")
    shutil.copy(PROJECT / "LICENSE", folder / "Licenses/Video QC.txt")
    copy_python_license(folder / "Licenses")

    # The same name every time, so that a link to the newest one keeps working.
    name = out / "Video-QC-windows"
    return Path(shutil.make_archive(str(name), "zip", out, APP))


def draw_icon_file(folder: Path) -> Path:
    """Save the icon that Windows shows for the app's file."""
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    app = QGuiApplication.instance() or QGuiApplication([])  # needed for drawing
    folder.mkdir(parents=True, exist_ok=True)
    file = folder / "icon.ico"
    file.write_bytes(windows_icon())
    del app
    return file


def write_version_file(folder: Path) -> Path:
    """Save what Windows shows about the program when someone asks for its properties."""
    numbers = (*map(int, __version__.split(".")), 0)
    file = folder / "version.txt"
    file.write_text(f"""VSVersionInfo(
  ffi=FixedFileInfo(filevers={numbers}, prodvers={numbers}),
  kids=[
    StringFileInfo([StringTable('040904B0', [
      StringStruct('FileDescription', '{APP}'),
      StringStruct('FileVersion', '{__version__}'),
      StringStruct('ProductName', '{APP}'),
      StringStruct('ProductVersion', '{__version__}'),
      StringStruct('OriginalFilename', '{APP}.exe')])]),
    VarFileInfo([VarStruct('Translation', [1033, 1200])])
  ]
)
""", encoding="utf-8")
    return file


def check_ffmpeg(program: Path) -> None:
    """Stop if this isn't the FFmpeg copy that we have the right to share."""
    about = subprocess.run(
        [program, "-version"], capture_output=True, text=True, check=True).stdout
    if "--enable-gpl" in about or "--enable-nonfree" in about:
        raise SystemExit("This FFmpeg copy is not LGPL, so don't share it.")
    if FFMPEG_VERSION not in about:
        raise SystemExit(f"Expected FFmpeg {FFMPEG_VERSION}. To use another one, "
                         "update this script and packaging/licenses/About.txt.")


def main() -> None:
    parser = argparse.ArgumentParser(description="Build the Windows app.")
    parser.add_argument("--ffmpeg", type=Path, required=True)
    parser.add_argument("--out", type=Path, default=Path.home() / "video-qc-builds")
    options = parser.parse_args()
    finished = build(options.ffmpeg, options.out)
    print(f"Built {finished} ({finished.stat().st_size / 1_000_000:.0f} MB)")
    # A fingerprint of the file. The release notes give it, so anyone can make sure
    # that the zip they have is the one that was checked.
    print(f"SHA-256 {hashlib.sha256(finished.read_bytes()).hexdigest()}")


if __name__ == "__main__":
    main()
