"""Lets a script check the packaged app, by writing down what its window shows.

    Video QC --self-check result.txt video.mp4

It checks the video as usual, plays it to the end without sound, and closes. Give it a
folder instead, and it saves the report as result.html, the way a teacher would. macOS
only lets a script read another app's window with a special permission, so the app
has to say what it shows.
"""

from pathlib import Path

from PySide6.QtCore import QObject, Qt, QTimer
from PySide6.QtMultimedia import QVideoFrame
from PySide6.QtWidgets import QLabel, QWidget

from video_qc.ui.main_window import MainWindow

FLAG = "--self-check"
GIVE_UP = 60_000  # milliseconds


class SelfCheck(QObject):
    def __init__(self, window: MainWindow, result: Path):
        super().__init__(window)
        self.window, self.result = window, result
        self.lines: list[str] = []
        self.pictures = 0
        self.review = window.review
        self.review.player.volume = 0.0
        window.ask_about_list = lambda: "discard"  # nobody is there to answer
        # Queued, so that the window has finished showing something before it is read.
        queued = Qt.ConnectionType.QueuedConnection
        window.check_finished.connect(self._checked, queued)
        self.review.player.sink.videoFrameChanged.connect(self._count)
        self.review.player.changed.connect(self._played, queued)
        QTimer.singleShot(GIVE_UP, self, lambda: self._finish("Gave up waiting"))

    def _checked(self) -> None:
        page = self.window.pages.currentWidget()
        self.lines += [label.text() for label in page.findChildren(QLabel)]
        self.lines += [part.accessibleName() for part in page.findChildren(QWidget)]
        if page is self.window.batch:
            saved = self.window.write_report(self.result.with_suffix(".html"))
            self._finish("Saved the report" if saved else "Could not save the report")
            return
        if page is not self.review:
            self._finish("Not checked")
            return
        self.review.timeline.go_to(0.0)
        self.review.run_up = 0.0
        self.review.play.click()

    def _count(self, frame: QVideoFrame) -> None:
        # Frames that arrive before it starts playing, and stills, don't count.
        player = self.review.player
        if player.showing and not player.filling and frame.isValid():
            self.pictures += 1

    def _played(self, playing: bool) -> None:
        if not playing:
            self._finish(f"Played {self.pictures} pictures, "
                         f"to {self.review.time.text()}")

    def _finish(self, words: str) -> None:
        if self.result.exists():
            return
        lines = [line for line in (*self.lines, words) if line]
        self.result.write_text("\n".join(lines) + "\n", encoding="utf-8")
        self.window.close()
