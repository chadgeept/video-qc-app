"""Builds the Windows app that needs no setup, and zips it.

    python packaging/build_windows.py --ffmpeg <the unzipped FFmpeg folder>

It has to be the FFmpeg copy that packaging/licenses/About.txt describes, because
that file tells people which version they have and where its source code is.
Builds are large, so they go in your home folder and not in the project.
"""

import argparse
import os
import shutil
import subprocess
import tomllib
from pathlib import Path

import PyInstaller.__main__
from PySide6.QtGui import QGuiApplication

from shared import copy_python_license, remove_unused_qt
from video_qc.ui.icon import windows_icon

PROJECT = Path(__file__).resolve().parent.parent
APP = "Video QC"
LICENSES = PROJECT / "packaging/licenses"
FFMPEG_VERSION = "n9.1-7-gb19b76de55"  # also named in licenses/About.txt


def build(ffmpeg: Path, out: Path) -> Path:
    """Return the finished zip."""
    programs = [ffmpeg / "bin" / f"{name}.exe" for name in ("ffmpeg", "ffprobe")]
    libraries = sorted((ffmpeg / "bin").glob("*.dll"))  # only some copies have these
    needed = [*programs, *libraries]
    for file in programs:
        if not file.is_file():
            raise SystemExit(f"Missing from the FFmpeg folder: {file}")
    check_ffmpeg(programs[0])

    icon = draw_icon_file(out / "work")
    PyInstaller.__main__.run([
        str(PROJECT / "src/video_qc/ui/app.py"),
        "--name", APP,
        "--icon", str(icon),
        "--windowed",
        "--noconfirm",
        "--log-level", "WARN",
        "--paths", str(PROJECT / "src"),
        "--distpath", str(out),
        "--workpath", str(out / "work"),
        "--specpath", str(out / "work"),
    ])

    folder = out / APP
    remove_unused_qt(folder)
    inside = folder / "_internal" / "ffmpeg"
    inside.mkdir()
    for file in needed:
        shutil.copy2(file, inside)
    shutil.copy2(PROJECT / "packaging/Read me first.txt", folder)
    shutil.copytree(LICENSES, folder / "Licenses")
    shutil.copy(PROJECT / "LICENSE", folder / "Licenses/Video QC.txt")
    copy_python_license(folder / "Licenses")

    details = tomllib.loads((PROJECT / "pyproject.toml").read_text(encoding="utf-8"))
    version = details["project"]["version"]
    name = out / f"Video-QC-{version}-trial-windows"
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


if __name__ == "__main__":
    main()
