"""Tests for finding FFmpeg, both while developing and in the packaged app."""

import subprocess
import sys
import time
from pathlib import Path

import pytest

from video_qc.media import ffmpeg, preview, probe


def test_uses_the_installed_copy_while_developing():
    assert ffmpeg.find_program("ffprobe") == "ffprobe"


def test_packaged_app_never_uses_another_copy(monkeypatch, tmp_path):
    monkeypatch.setattr(sys, "frozen", True, raising=False)
    monkeypatch.setattr(sys, "_MEIPASS", str(tmp_path), raising=False)
    assert ffmpeg.find_program("ffprobe").startswith(str(tmp_path / "ffmpeg"))
    with pytest.raises(ffmpeg.MediaError, match="Unzip the app again"):
        ffmpeg.start(["ffprobe", "-version"], stdout=subprocess.PIPE)


@pytest.mark.skipif(sys.platform != "win32", reason="only Windows has stand-ins")
def test_stopping_a_stand_in_also_stops_the_real_program(tmp_path):
    # The stand-in starts a second program, which keeps a file open. Windows won't
    # delete a file that is open, so deleting it proves the second one stopped.
    file = tmp_path / "in use.txt"
    real = f"import time; f = open({str(file)!r}, 'w'); print('ready', flush=True); time.sleep(60)"
    stand_in = f"import subprocess, sys; subprocess.run([sys.executable, '-c', {real!r}])"
    # In a venv, sys.executable is itself a stand-in, so use the real Python.
    process = ffmpeg.start([sys._base_executable, "-c", stand_in],
                           stdout=subprocess.PIPE, text=True)
    with process:
        assert process.stdout.readline().strip() == "ready"
        ffmpeg.stop(process)
    # Windows can take a moment to let go of the file. The second program would keep
    # it for a minute, so a few seconds is still proof.
    give_up = time.monotonic() + 10
    while True:
        try:
            file.unlink()
            break
        except PermissionError:
            if time.monotonic() > give_up:
                raise
            time.sleep(0.1)


@pytest.mark.parametrize("module, look", [
    (ffmpeg, lambda stop: ffmpeg.analyse(
        Path("a.mp4"), [], lambda seconds: None, stop).__enter__()),
    (probe, lambda stop: probe.read_media_info(__file__, stop)),
    (preview, lambda stop: preview.read_wave(Path("a.mp4"), 1.0, stop)),
])
def test_can_stop_a_program_that_has_gone_quiet(monkeypatch, module, look):
    # A video on a network drive can keep FFmpeg waiting without a word.
    started = []

    def stalled(command, **options):
        started.append(real([sys._base_executable, "-c", "import time; time.sleep(60)"],
                            **options))
        return started[0]

    real = ffmpeg.start
    monkeypatch.setattr(module, "start", stalled)
    before = time.monotonic()
    with pytest.raises(ffmpeg.Cancelled):
        look(lambda: True)
    assert time.monotonic() - before < 20
    assert started[0].poll() is not None
