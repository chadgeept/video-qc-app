"""Checks videos in the background, so the window never freezes."""

from threading import Event

from PySide6.QtCore import QThread, Signal

from video_qc.batch import check_one, explain_unexpected, find_videos
from video_qc.core.assignment import Assignment
from video_qc.media.ffmpeg import Cancelled, MediaError
from video_qc.scan import check_video


class Stoppable(QThread):
    """A background job that can be asked to stop.

    Qt has its own way to ask, but only the job itself may look at that. Here another
    thread looks too, so that a job which is stuck can still be stopped.
    """

    def __init__(self, parent=None):
        super().__init__(parent)
        self._stop = Event()

    def stop(self) -> None:
        self._stop.set()

    def should_stop(self) -> bool:
        return self._stop.is_set()


class CheckWorker(Stoppable):
    progress = Signal(float)  # from 0 to 1
    succeeded = Signal(object)  # a Report
    failed = Signal(str)  # a message to show
    cancelled = Signal()

    def __init__(self, path: str, parent=None, assignment: Assignment | None = None):
        super().__init__(parent)
        self.path = path
        self.assignment = assignment

    def run(self) -> None:
        try:
            report = check_video(
                self.path, self.progress.emit, self.should_stop,
                self.assignment,
            )
        except Cancelled:
            self.cancelled.emit()
        except MediaError as error:
            self.failed.emit(str(error))
        except Exception as error:  # never leave the window waiting forever
            self.failed.emit(explain_unexpected(error))
        else:
            self.succeeded.emit(report)


class BatchWorker(Stoppable):
    """Checks many videos. One at a time, so an older computer can keep up."""

    found = Signal(list)  # each video's path, and a name to show
    progress = Signal(int, float)  # which video, and how far from 0 to 1
    checked = Signal(int, object)  # which video, and its Result

    def __init__(self, places: list[str], parent=None,
                 assignment: Assignment | None = None):
        super().__init__(parent)
        self.places = places
        self.assignment = assignment
        self.found_any = False  # read once it has finished
        self.others = 0  # files that could be videos, but are not checked

    def run(self) -> None:
        stop = self.should_stop
        try:
            others = set()  # one folder can be inside another
            videos = find_videos(self.places, stop, others.add)
            self.others = len(others - {path for path, _ in videos})
            self.found_any = bool(videos)
            self.found.emit(videos)
            for number, (path, _) in enumerate(videos):
                if stop():
                    return
                self.progress.emit(number, 0.0)
                self.checked.emit(number, check_one(
                    path, lambda fraction: self.progress.emit(number, fraction),
                    stop, self.assignment))
        except Cancelled:
            pass  # what is already checked still counts
