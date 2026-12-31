"""Builds the Mac app that needs no setup, and zips it.

    ~/video-qc-builds/python-mac/venv/bin/python packaging/build_mac.py

Run packaging/prepare_mac.sh first. It makes that Python, and the FFmpeg copy that goes
inside the app.
Builds are large, so they go in your home folder and not in the project.
"""

import argparse
import os
import plistlib
import shutil
import subprocess
import tomllib
from pathlib import Path

import PyInstaller.__main__
import PySide6
from macholib.mach_o import LC_BUILD_VERSION, LC_VERSION_MIN_MACOSX
from macholib.MachO import MachO
from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QGuiApplication, QPainter, QPixmap

from video_qc.core.assignment import FILE_ENDING
from shared import copy_python_license, remove_unused_qt
from video_qc.ui.icon import paint_logo

PROJECT = Path(__file__).resolve().parent.parent
APP = "Video QC"
IDENTIFIER = "io.github.chadgeept.video-qc"
# These are also named in prepare_mac.sh and mac/About.txt.
FFMPEG_VERSION = "9.1"
QT_VERSION = "6.11.3"
BUILDS = Path.home() / "video-qc-builds"
# Never used. Leaving them out also leaves out OpenSSL, as the app never goes online.
UNUSED = ("ssl", "_ssl", "_hashlib", "tkinter", "sqlite3", "readline", "curses")


def build(ffmpeg: Path, out: Path) -> Path:
    """Return the finished zip."""
    if PySide6.__version__ != QT_VERSION:
        raise SystemExit(f"Expected Qt {QT_VERSION}, not {PySide6.__version__}. Use "
                         "the Python that prepare_mac.sh made.")
    programs = [ffmpeg / name for name in ("ffmpeg", "ffprobe")]
    for file in programs:
        if not file.is_file():
            raise SystemExit(f"Missing: {file}. Run prepare_mac.sh first.")
        check_ffmpeg(file)

    folder = out / APP  # what people see when they open the zip
    if folder.exists():
        shutil.rmtree(folder)
    details = tomllib.loads((PROJECT / "pyproject.toml").read_text(encoding="utf-8"))
    version = details["project"]["version"]
    options = [
        "--name", APP,
        "--icon", str(draw_icon_file(out / "work")),
        "--windowed",
        "--noconfirm",
        "--log-level", "WARN",
        "--target-arch", "arm64",
        "--osx-bundle-identifier", IDENTIFIER,
        "--paths", str(PROJECT / "src"),
        "--distpath", str(out / "work/made"),
        "--workpath", str(out / "work"),
        "--specpath", str(out / "work"),
    ]
    for file in programs:
        options += ["--add-binary", f"{file}:ffmpeg"]
    for name in UNUSED:
        options += ["--exclude-module", name]
    PyInstaller.__main__.run([str(PROJECT / "src/video_qc/ui/app.py"), *options])

    folder.mkdir(parents=True)
    app = folder / f"{APP}.app"
    shutil.copytree(out / "work/made" / app.name, app, symlinks=True)
    remove_unused_qt(app)
    describe(app, version)
    shutil.copy2(PROJECT / "packaging/mac/Read me first.txt", folder)
    licenses = folder / "Licenses"
    licenses.mkdir()
    for name in ("About.txt", "dav1d.txt"):
        shutil.copy2(PROJECT / "packaging/mac" / name, licenses)
    for name in ("GPL-3.0.txt", "LGPL-3.0.txt"):
        shutil.copy2(PROJECT / "packaging/licenses" / name, licenses)
    shutil.copy(PROJECT / "LICENSE", licenses / "Video QC.txt")
    copy_python_license(licenses)

    # The same name every time, so that a link to the newest one keeps working.
    finished = out / "Video-QC-mac.zip"
    finished.unlink(missing_ok=True)
    # Python's own zip tool would break the links inside the app.
    subprocess.run(["ditto", "-c", "-k", "--norsrc", "--noextattr", "--keepParent",
                    folder, finished], check=True)
    return finished


def describe(app: Path, version: str) -> None:
    """Tell macOS which files the app opens, and which Macs can run it."""
    file = app / "Contents/Info.plist"
    facts = plistlib.loads(file.read_bytes())
    kind = f"{IDENTIFIER}.assignment"
    facts |= {
        "CFBundleShortVersionString": version,
        "CFBundleVersion": version,
        "LSMinimumSystemVersion": oldest_macos(app),
        "CFBundleDocumentTypes": [
            {"CFBundleTypeName": "Video QC assignment", "CFBundleTypeRole": "Editor",
             "LSHandlerRank": "Owner", "LSItemContentTypes": [kind]},
            # "Alternate" means it is offered, but doesn't take over from other apps.
            {"CFBundleTypeName": "Video", "CFBundleTypeRole": "Viewer",
             "LSHandlerRank": "Alternate",
             "LSItemContentTypes": ["public.movie", "public.folder"]},
        ],
        "UTExportedTypeDeclarations": [{
            "UTTypeIdentifier": kind,
            "UTTypeDescription": "Video QC assignment",
            "UTTypeConformsTo": ["public.data"],
            "UTTypeTagSpecification": {
                "public.filename-extension": [FILE_ENDING.lstrip(".")]},
        }],
    }
    file.write_bytes(plistlib.dumps(facts))
    # Changing that file breaks the app's seal, and a Mac won't open a broken one.
    # "-" means nobody vouches for the app. That would need a paid Apple account.
    subprocess.run(["codesign", "--force", "--sign", "-", app], check=True)


def oldest_macos(app: Path) -> str:
    """The oldest macOS that every part of the app can run on.

    What a part says it needs isn't always true, so ask the files themselves. Without
    this, the app could crash on an older Mac instead of saying what it needs.
    """
    needed = {}
    for file in app.rglob("*"):
        if file.is_symlink() or not file.is_file():
            continue
        with open(file, "rb") as start:
            if start.read(4) != b"\xcf\xfa\xed\xfe":  # not a 64-bit Mac program
                continue
        for load, command, _ in MachO(str(file)).headers[0].commands:
            if load.cmd == LC_BUILD_VERSION:
                needed[file] = command.minos
            elif load.cmd == LC_VERSION_MIN_MACOSX:
                needed[file] = command.version
    newest = max(needed.values())
    version = f"{newest >> 16}.{newest >> 8 & 0xFF}"
    names = sorted(file.name for file, value in needed.items() if value == newest)
    print(f"Needs macOS {version} or newer, because of {len(names)} parts, "
          f"such as {names[0]}")
    return version


def draw_icon_file(folder: Path) -> Path:
    """Save the icon that a Mac shows for the app."""
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    app = QGuiApplication.instance() or QGuiApplication([])  # needed for drawing
    pictures = folder / "icon.iconset"
    pictures.mkdir(parents=True, exist_ok=True)
    for size in (16, 32, 128, 256, 512):
        for scale, ending in ((1, ""), (2, "@2x")):
            side = size * scale
            picture = QPixmap(side, side)
            picture.fill(Qt.GlobalColor.transparent)
            painter = QPainter(picture)
            painter.setRenderHint(QPainter.RenderHint.Antialiasing)
            edge = side * 100 / 1024  # the empty border that Apple asks for
            paint_logo(painter, QRectF(edge, edge, side - 2 * edge, side - 2 * edge))
            painter.end()
            picture.save(str(pictures / f"icon_{size}x{size}{ending}.png"))
    file = folder / "icon.icns"
    subprocess.run(["iconutil", "-c", "icns", pictures, "-o", file], check=True)
    del app
    return file


def check_ffmpeg(program: Path) -> None:
    """Stop if this isn't the FFmpeg copy that we have the right to share."""
    about = subprocess.run(
        [program, "-version"], capture_output=True, text=True, check=True).stdout
    if "--enable-gpl" in about or "--enable-nonfree" in about:
        raise SystemExit("This FFmpeg copy is not LGPL, so don't share it.")
    if f"version {FFMPEG_VERSION} " not in about:
        raise SystemExit(f"Expected FFmpeg {FFMPEG_VERSION}. To use another one, "
                         "update both Mac build scripts and packaging/mac/About.txt.")


def main() -> None:
    parser = argparse.ArgumentParser(description="Build the Mac app.")
    parser.add_argument("--ffmpeg", type=Path,
                        default=BUILDS / f"ffmpeg-{FFMPEG_VERSION}-mac")
    parser.add_argument("--out", type=Path, default=BUILDS)
    options = parser.parse_args()
    finished = build(options.ffmpeg.resolve(), options.out.resolve())
    print(f"Built {finished} ({finished.stat().st_size / 1_000_000:.0f} MB)")


if __name__ == "__main__":
    main()
