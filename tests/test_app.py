"""Tests for opening files from outside the app, and for its self-check."""

import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import subprocess
import sys

from PySide6.QtCore import QCoreApplication, QEvent, QObject, QUrl
from PySide6.QtGui import QFileOpenEvent
from PySide6.QtWidgets import QApplication

from video_qc.ui.app import FileOpener, make_app
from video_qc.ui.main_window import MainWindow


def test_files_opened_together_on_a_mac_arrive_together(tmp_path):
    app = make_app()
    opener = FileOpener(app)
    app.installEventFilter(opener)
    seen = []
    opener.opened.connect(seen.append)
    paths = [(tmp_path / name).as_posix() for name in ("a.mp4", "class.videoqc")]
    for path in paths:
        QCoreApplication.sendEvent(app, QFileOpenEvent(QUrl.fromLocalFile(path)))
    assert seen == []  # it waits, in case there are more
    QApplication.processEvents()
    assert seen == [paths]
    app.removeEventFilter(opener)


def test_other_events_are_left_alone():
    app = make_app()
    assert not FileOpener(app).eventFilter(QObject(), QEvent(QEvent.Type.User))


def test_a_file_can_not_interrupt_a_form():
    make_app()
    window = MainWindow()
    window.pages.setCurrentWidget(window.form)
    window.open_if_free(["a video.mp4"])
    assert window.worker is None
    assert window.pages.currentWidget() is window.form
    window.close()


def self_check(tmp_path, video):
    result = tmp_path / "result.txt"
    subprocess.run([sys.executable, "-m", "video_qc.ui.app", "--self-check",
                    str(result), str(video)], check=True, timeout=90)
    return result.read_text(encoding="utf-8").splitlines()


def test_self_check_writes_down_what_the_window_shows(tmp_path):
    video = tmp_path / "a.mp4"
    subprocess.run(
        ["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "testsrc2=s=320x180:r=30:d=2",
         "-f", "lavfi", "-i", "sine=d=2", "-vf",
         "drawbox=c=black:t=fill:enable='eq(n,45)'", "-c:v", "mpeg4", "-q:v", "4",
         str(video)], check=True)
    lines = self_check(tmp_path, video)
    assert "Black flash, 0:01" in lines
    assert lines[-1].startswith("Played ")


def test_self_check_saves_a_report_for_a_folder(tmp_path):
    folder = tmp_path / "Period 3"
    folder.mkdir()
    (folder / "essay.mp4").write_text("This is not a video")
    lines = self_check(tmp_path, folder)
    assert lines[-1] == "Saved the report"
    report = (tmp_path / "result.html").read_text(encoding="utf-8")
    assert "Video check: Period 3" in report
    assert "essay.mp4" in report


def test_self_check_says_when_a_video_can_not_be_checked(tmp_path):
    video = tmp_path / "essay.mp4"
    video.write_text("This is not a video")
    lines = self_check(tmp_path, video)
    assert any("not a video file" in line for line in lines)
    assert lines[-1] == "Not checked"


def test_self_check_without_a_place_to_write_says_how_to_use_it():
    made = subprocess.run([sys.executable, "-m", "video_qc.ui.app", "--self-check"],
                          capture_output=True, text=True, timeout=30)
    assert made.returncode == 2
    assert "--self-check result.txt video.mp4" in made.stderr
    assert "Traceback" not in made.stderr
