"""Fetches still pictures and the sound wave in the background, so the window never
waits for them.
"""

from pathlib import Path

from PySide6.QtCore import QObject, Signal
from PySide6.QtGui import QImage

from video_qc.media.ffmpeg import Cancelled, MediaError
from video_qc.media.preview import grab_still, read_wave
from video_qc.media.probe import MediaInfo
from video_qc.ui.worker import Stoppable


class Task(Stoppable):
    """Runs one job. If it can't be done, the result stays empty."""

    def __init__(self, path: Path, job, parent: QObject):
        super().__init__(parent)
        self.path = path
        self.job = job
        self.result = None

    def run(self) -> None:
        try:
            self.result = self.job(self.should_stop)
        except (Cancelled, MediaError, OSError):
            pass  # a missing preview shouldn't get in the way of the results


class Previews(QObject):
    picture = Signal(QImage)
    wave = Signal(object)

    def __init__(self, parent: QObject):
        super().__init__(parent)
        self.path: Path | None = None
        self.wanted: float | None = None
        self.still: Task | None = None
        self.listening: Task | None = None

    def open(self, path: Path) -> None:
        """Start on a video. Pictures come when they are asked for."""
        self.stop()
        self.path = path

    def listen(self, info: MediaInfo) -> None:
        """Fetch the sound wave, if the video has sound."""
        if info.audio and info.duration:
            self.listening = Task(
                info.path,
                lambda should_stop: read_wave(info.path, info.duration, should_stop),
                self)
            self.listening.finished.connect(self._heard)
            self.listening.start()

    def show(self, seconds: float) -> None:
        """Ask for a picture. When dragging, only the latest one matters."""
        self.wanted = seconds
        if self.still is None:
            self._next()

    def stop(self) -> None:
        self.wanted = None
        for task in (self.still, self.listening):
            if task is not None:
                task.finished.disconnect()
                task.stop()
                task.wait()
                task.deleteLater()
        self.still = self.listening = None

    def _next(self) -> None:
        path, seconds, self.wanted = self.path, self.wanted, None
        self.still = Task(
            path,
            lambda should_stop: QImage.fromData(grab_still(path, seconds, should_stop)),
            self)
        self.still.finished.connect(self._seen)
        self.still.start()

    def _seen(self) -> None:
        task = self.still
        if not _is_done(task):
            return
        self.still = None
        self.picture.emit(task.result if task.result is not None else QImage())
        task.deleteLater()
        if self.wanted is not None:
            self._next()

    def _heard(self) -> None:
        task = self.listening
        if not _is_done(task):
            return
        self.listening = None
        if task.result is not None:
            self.wave.emit(task.result)
        task.deleteLater()


def _is_done(task: Task | None) -> bool:
    """A message from a task that was stopped can still arrive after the next task
    has started. Acting on it would delete a thread that is running, and crash.
    """
    return task is not None and task.isFinished() and task.wait()
