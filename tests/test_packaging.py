"""Tests for the parts of the build scripts that can run without building the app."""

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "packaging"))

from shared import fingerprint, read_me_for, remove_openssl  # noqa: E402 (needs the line above)
from video_qc import __version__  # noqa: E402

PACKAGING = Path(__file__).resolve().parent.parent / "packaging"


def test_openssl_is_taken_out_of_the_windows_app(tmp_path):
    # The first two came from the PC that made the build, not from Qt or Python.
    stray = ["libssl-3-x64.dll", "libcrypto-3-x64.dll", "libcrypto-3.dll",
             "PySide6/plugins/tls/qopensslbackend.dll"]
    needed = ["PySide6/plugins/tls/qschannelbackend.dll", "PySide6/Qt6Core.dll",
              "python313.dll", "ffmpeg/avcodec-62.dll"]
    for name in stray + needed:
        file = tmp_path / "_internal" / name
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_text("")
    remove_openssl(tmp_path)
    left = sorted(file.relative_to(tmp_path / "_internal").as_posix()
                  for file in tmp_path.rglob("*") if file.is_file())
    assert left == sorted(needed)


@pytest.mark.parametrize("file", ["Read me first.txt", "mac/Read me first.txt"])
def test_the_read_me_in_the_download_names_the_version(file):
    words = read_me_for(PACKAGING / file, __version__)
    assert words.startswith(f"VIDEO QC {__version__} - TRIAL VERSION")
    assert "TO START" in words  # the rest is still there


def test_a_read_me_without_the_heading_stops_the_build(tmp_path):
    file = tmp_path / "Read me first.txt"
    file.write_text("Something else\n", encoding="utf-8")
    with pytest.raises(SystemExit):
        read_me_for(file, __version__)


def test_a_fingerprint_changes_when_any_file_does(tmp_path):
    first, second = tmp_path / "a.dll", tmp_path / "b.exe"
    first.write_bytes(b"one")
    second.write_bytes(b"two")
    before = fingerprint([first, second])
    assert before == fingerprint([second, first])  # the order doesn't matter
    second.write_bytes(b"changed")
    assert fingerprint([first, second]) != before
    second.write_bytes(b"two")
    renamed = second.rename(tmp_path / "c.exe")
    assert fingerprint([first, renamed]) != before  # the names count too
