"""The app window. It has a bar along the top, and shows one page at a time."""

from datetime import date
from pathlib import Path

from PySide6.QtCore import QStandardPaths, QUrl, Signal
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import (
    QFileDialog, QHBoxLayout, QMainWindow, QMenu, QStackedWidget, QVBoxLayout, QWidget,
)

from video_qc.batch import VIDEO_ENDINGS, explain_unexpected
from video_qc.core.assignment import (
    FILE_ENDING, Assignment, AssignmentError, load_assignment, save_assignment,
)
from video_qc.scan import Report
from video_qc.ui import wording
from video_qc.ui.assignment_page import AssignmentPage
from video_qc.ui.batch_page import BatchPage
from video_qc.ui.checking_page import CheckingPage
from video_qc.ui.error_page import ErrorPage
from video_qc.ui.help import HelpWindow
from video_qc.ui.previews import Previews
from video_qc.ui.review_page import ReviewPage
from video_qc.ui.saved_report import make_page
from video_qc.ui.start_page import StartPage
from video_qc.ui.unsaved import ask_about_list
from video_qc.ui.widgets import button, logo_mark, set_look, show_file_name, text
from video_qc.ui.worker import BatchWorker, CheckWorker

VIDEO_FILES = f"Videos ({' '.join(f'*{ending}' for ending in VIDEO_ENDINGS)})"
ASSIGNMENT_FILES = f"Assignments (*{FILE_ENDING})"
PEEK = 1.0  # seconds in, as many videos start with black
LONGEST_LABEL = 32  # characters of an assignment's name to show in the bar


class TopBar(QWidget):
    def __init__(self, go_to_start, open_help):
        super().__init__()
        self.setObjectName("page")
        name = text("Video QC", "strong")
        name.setWordWrap(False)
        self.file_name = text(name="soft")
        self.assignment = button("", lambda: None, name="plain")
        self.menu = QMenu(self.assignment)
        self.assignment.setMenu(self.menu)
        self.start_over = button("New check", go_to_start, name="plain")
        self.help = button("Help", open_help, name="plain")

        layout = QHBoxLayout(self)
        layout.setContentsMargins(20, 8, 12, 8)
        layout.setSpacing(10)
        layout.addWidget(logo_mark(26))
        layout.addWidget(name)
        layout.addSpacing(8)
        layout.addWidget(self.file_name)
        layout.addStretch()
        for made in (self.assignment, self.start_over, self.help):
            layout.addWidget(made)


class MainWindow(QMainWindow):
    check_finished = Signal()  # sent when a check ends, for any reason

    def __init__(self):
        super().__init__()
        self.setWindowTitle("Video QC")
        # Small enough for an older laptop with its text made larger.
        self.setMinimumSize(740, 440)
        room = self.screen().availableSize()
        self.resize(min(1180, room.width() - 40), min(780, room.height() - 60))
        self.setAcceptDrops(True)
        self.worker: CheckWorker | None = None
        self.many: BatchWorker | None = None  # while checking a whole folder
        self.assignment: Assignment | None = None
        # Only kept while the app is open. School computers are shared, so nothing
        # about anyone's video is saved unless a teacher saves a report.
        self.last: Report | None = None
        self.last_before: Report | None = None  # what the last one was compared with
        self.last_was_many = False
        self.list_name = ""  # the folder that was checked, if it was only one
        self.compare_with: Report | None = None  # while asking for a new version
        self.before: Report | None = None  # what the running check is compared with
        self.ask_about_list = lambda: ask_about_list(self)  # tests answer for it
        self.closing = False

        self.previews = Previews(self)
        self.bar = TopBar(self.go_to_start, self.open_help)
        self.start = StartPage(
            self.choose_file, self.choose_folder, self.open_last_check,
            self.back_to_list)
        self.form = AssignmentPage(self.save_form, self.go_to_start)
        self.checking = CheckingPage(self.cancel)
        self.review = ReviewPage(
            self.ask_for_new_version, self.go_to_start, self.back_to_list)
        self.batch = BatchPage(
            self.stop_many, self.open_from_list, self.save_report)
        self.error = ErrorPage(self.choose_file, self.go_to_start)
        self.review.look.connect(self.previews.show)
        self.review.changed.connect(self._changed)
        self.previews.picture.connect(self.checking.picture.show_image)
        self.previews.picture.connect(self.review.show_still)
        self.previews.wave.connect(self.review.timeline.show_wave)

        self.pages = QStackedWidget()
        for page in (self.start, self.form, self.checking, self.review, self.batch,
                     self.error):
            self.pages.addWidget(page)
        content = QWidget()
        content.setObjectName("page")
        layout = QVBoxLayout(content)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        layout.addWidget(self.bar)
        layout.addWidget(self.pages, stretch=1)
        self.setCentralWidget(content)
        self.use_assignment(None)

    def show_page(self, page: QWidget, path: str | Path = "") -> None:
        """The bar only offers what makes sense on each page."""
        self.pages.setCurrentWidget(page)
        self.bar.assignment.setVisible(page is self.start)
        self.bar.start_over.setVisible(
            page in (self.review, self.batch) and self.many is None)
        show_file_name(self.bar.file_name, str(path), 280)

    def go_to_start(self) -> None:
        self.previews.stop()
        self.compare_with = None
        self.start.ask_for()
        self.start.last.setVisible(self.last is not None or self.last_was_many)
        # Checking one video must not lose a whole class.
        self.start.last_list.setVisible(
            self.batch.checked > 0 and not self.last_was_many)
        self.show_page(self.start)
        self.start.choose.setFocus()

    def ask_for_new_version(self, of: Report | None = None) -> None:
        """Go to the start, and compare the next video with the last one."""
        report = of or self.last
        self.go_to_start()
        self.compare_with = report
        self.start.ask_for(report.info.path.name)

    def open_help(self) -> None:
        HelpWindow(self).open()

    # The assignment

    def use_assignment(self, assignment: Assignment | None, note: str = "") -> None:
        self.assignment = assignment
        menu = self.bar.menu
        menu.clear()
        if assignment:
            name = assignment.name
            if len(name) > LONGEST_LABEL:
                name = f"{name[:LONGEST_LABEL].strip()}..."
            # Qt would turn a single & into an underline.
            label = f"Assignment: {name}".replace("&", "&&")
            menu.addAction("Open a different one", self.choose_assignment)
            menu.addAction("Edit it", self.edit_assignment)
            menu.addAction("Stop using it", self.clear_assignment)
            note = note or f"Checking for: {wording.summary(assignment)}"
        else:
            label = "Add an assignment"
            menu.addAction("Open one from your teacher", self.choose_assignment)
            menu.addAction("Make one for your class", self.edit_assignment)
        self.bar.assignment.setText(label)
        self.start.show_note(note)
        self.go_to_start()

    def choose_assignment(self) -> None:
        path, _ = QFileDialog.getOpenFileName(
            self, "Open an assignment", "", f"{ASSIGNMENT_FILES};;All files (*)")
        if path:
            self.open_assignment(path)

    def open_assignment(self, path: str) -> bool:
        """True if it could be read. If not, the first page says why."""
        try:
            self.use_assignment(load_assignment(path))
        except AssignmentError as error:
            # Don't go on checking against an older one by mistake.
            self.use_assignment(None, str(error))
            return False
        return True

    def clear_assignment(self) -> None:
        self.use_assignment(None)

    def edit_assignment(self) -> None:
        self.show_page(self.form)
        self.form.begin(self.assignment)

    def save_form(self) -> None:
        try:
            assignment = self.form.assignment()
        except ValueError as error:
            self.form.show_problem(str(error))
            return
        self.form.show_problem("")
        path, _ = QFileDialog.getSaveFileName(
            self, "Save the assignment", _file_name(assignment.name, FILE_ENDING),
            ASSIGNMENT_FILES)
        if not path:
            return
        try:
            save_assignment(assignment, path)
        except OSError:
            self.form.show_problem(
                "The file could not be saved there. Try a different folder.")
            return
        self.use_assignment(
            assignment,
            f"Saved as {Path(path).name}. Share that file with your class, the same "
            "way you share a handout. Students open it here, then check their video.")

    # Choosing a video

    def choose_file(self) -> None:
        path, _ = QFileDialog.getOpenFileName(
            self, "Choose a video", "", f"{VIDEO_FILES};;All files (*)")
        if path:
            self.open_file(path)  # the same as dropping it on the window

    def choose_folder(self) -> None:
        path = QFileDialog.getExistingDirectory(self, "Choose a folder of videos")
        if path:
            self.check_many([path])

    def dragEnterEvent(self, event) -> None:
        if self._can_drop() and _dropped_files(event):
            event.acceptProposedAction()
            set_look(self.start.drop, "active", "true")

    def dragLeaveEvent(self, event) -> None:
        set_look(self.start.drop, "active", "false")

    def dropEvent(self, event) -> None:
        set_look(self.start.drop, "active", "false")
        paths = _dropped_files(event)
        if self._can_drop() and paths:
            event.acceptProposedAction()
            self.open_files(paths)

    def open_if_free(self, paths: list[str]) -> None:
        """Open files that a Mac passes on, at the times when a drop would work."""
        if self._can_drop():
            self.open_files(paths)

    def open_files(self, paths: list[str]) -> None:
        """Open whatever was dropped: videos, folders, an assignment or a mix."""
        videos = []
        for path in paths:
            if path.lower().endswith(FILE_ENDING):
                if not self.open_assignment(path):
                    return  # checking without it could look like a match
            else:
                videos.append(path)
        if len(videos) == 1 and not Path(videos[0]).is_dir():
            self.open_file(videos[0])
        elif videos:
            self.check_many(videos)

    def open_file(self, path: str) -> None:
        """Open an assignment, or check a video."""
        if path.lower().endswith(FILE_ENDING):
            self.open_assignment(path)
        else:
            # Exporting over the old file is a new version of the same video. Any
            # other file could be a different video, so don't compare it.
            same = self.last is not None and Path(path) == self.last.info.path
            self.check(path, before=self.last if same else self.compare_with)

    def _can_drop(self) -> bool:
        """Not during a check, and not while a teacher is filling in the form."""
        return not self._is_busy() and self.pages.currentWidget() is not self.form

    def _is_busy(self) -> bool:
        return self.worker is not None or self.many is not None

    # Checking it

    def check(self, path: str, before: Report | None = None) -> None:
        if self._is_busy():
            return
        self.before = before
        self.worker = CheckWorker(path, self, self.assignment)
        self.worker.progress.connect(self.checking.show_progress)
        self.worker.succeeded.connect(self._succeeded)
        self.worker.failed.connect(self._failed)
        self.worker.cancelled.connect(self._cancelled)
        self.checking.begin()
        self.previews.open(Path(path))
        self.previews.show(PEEK)
        self.show_page(self.checking, path)
        self.checking.cancel.setFocus()
        self.worker.start()

    def cancel(self) -> None:
        if self.worker is not None:
            self.checking.cancel.setText("Stopping")
            self.worker.stop()

    def open_last(self) -> None:
        """Show the last results again."""
        self.previews.open(self.last.info.path)
        self.previews.listen(self.last.info)
        self.review.show_report(self.last, self.last_before)
        self.show_page(self.review, self.last.info.path)
        self.review.play.setFocus()

    def open_last_check(self) -> None:
        self.compare_with = None
        if self.last_was_many:
            self.back_to_list()
        else:
            self.open_last()

    def _succeeded(self, report: Report) -> None:
        if self.closing:
            return  # this was on its way when the window closed. Start nothing new
        was = self.last, self.last_before, self.last_was_many
        self.last_was_many = False
        self.last, self.last_before = report, self.before
        self.compare_with = None
        path = self.worker.path
        self._finish()
        try:
            self.open_last()
        except Exception as error:  # never leave the window saying "Checking"
            self.last, self.last_before, self.last_was_many = was
            self.previews.stop()
            self.error.show_error(explain_unexpected(error))
            self.show_page(self.error, path)
            self.error.again.setFocus()
        self.check_finished.emit()

    def _changed(self, report: Report) -> None:
        """Something was dismissed or put back, so keep that until the app closes."""
        if self.review.shown[2]:  # opened from a list
            self.batch.change(report)
        else:
            self.last = report

    def _failed(self, message: str) -> None:
        self.error.show_error(message)
        path = self.worker.path
        self.previews.stop()
        self._finish()
        self.show_page(self.error, path)
        self.error.again.setFocus()
        self.check_finished.emit()

    def _cancelled(self) -> None:
        self._finish()
        if self.compare_with:
            self.ask_for_new_version(self.compare_with)
        else:
            self.go_to_start()
        self.check_finished.emit()

    def _finish(self) -> None:
        self.checking.end()
        self.worker.wait()
        self.worker.deleteLater()
        self.worker = None

    # Checking many

    def check_many(self, places: list[str]) -> None:
        """Check several files, or every video in some folders."""
        if self._is_busy() or not self._list_can_go():
            return
        self.previews.stop()
        self.compare_with = None
        self.many = BatchWorker(places, self, self.assignment)
        self.many.found.connect(self._found)
        self.many.progress.connect(self.batch.show_progress)
        self.many.checked.connect(self.batch.show_result)
        self.many.finished.connect(self._many_finished)
        self.batch.begin()
        self.show_page(self.batch)
        self.batch.stop.setFocus()
        self.many.start()

    def _found(self, videos: list) -> None:
        if not videos:
            return  # the last list stays
        places = self.many.places
        folder = Path(places[0])
        self.list_name = folder.name if len(places) == 1 and folder.is_dir() else ""
        self.batch.show_videos(videos, self.many.others)

    def _list_can_go(self) -> bool:
        """Offer to save a list before it is lost. False means: keep everything."""
        if self.batch.checked == 0 or self.batch.saved:
            return True
        answer = self.ask_about_list()
        return self.save_report() if answer == "save" else answer == "discard"

    def stop_many(self) -> None:
        if self.many is not None:
            self.batch.stop.setText("Stopping")
            self.many.stop()

    def open_from_list(self, report: Report) -> None:
        self.previews.open(report.info.path)
        self.previews.listen(report.info)
        self.review.show_report(report, in_list=True)
        self.show_page(self.review, report.info.path)
        self.review.play.setFocus()

    def save_report(self) -> bool:
        """Save the list as a web page, and open it so it can be printed."""
        name = _file_name(
            f"{self._report_title().replace(':', '')} {date.today()}", ".html")
        documents = QStandardPaths.writableLocation(
            QStandardPaths.StandardLocation.DocumentsLocation)
        path, _ = QFileDialog.getSaveFileName(
            self, "Save the report", str(Path(documents, name)), "Web page (*.html)")
        if path and self.write_report(Path(path)):
            QDesktopServices.openUrl(QUrl.fromLocalFile(path))
            return True
        return False

    def write_report(self, path: Path) -> bool:
        """Save the list, say so, and return whether it worked."""
        try:
            path.write_text(
                make_page(self._report_title(), self.batch.videos, date.today(),
                          self.batch.skipped),
                encoding="utf-8", errors="replace")  # Macs allow very odd names
        except OSError:
            self.batch.words.setText(
                "The report could not be saved there. Try a different folder.")
            return False
        self.batch.words.setText(f"Saved as {path.name}.")
        self.batch.saved = True
        return True

    def _report_title(self) -> str:
        return f"Video check: {self.list_name}" if self.list_name else "Video check"

    def back_to_list(self) -> None:
        self.previews.stop()
        self.show_page(self.batch)
        self.batch.focus_row()

    def _many_finished(self) -> None:
        stopped, found = self.many.should_stop(), self.many.found_any
        others = self.many.others
        self.many.deleteLater()
        self.many = None
        # Someone may be looking at one of the videos. Don't take them away from it.
        reading = self.pages.currentWidget() is self.review
        if found:
            self.last_was_many = self.batch.checked > 0
        else:
            self.batch.restore()  # the list from before, if there was one
        if found and self.last_was_many:
            self.batch.end()
            if reading:
                self.show_page(self.review, self.review.path)
            else:
                self.back_to_list()
        elif stopped:
            self.go_to_start()
        else:
            self.error.show_error(
                "Video QC looked in that folder, and in the folders inside it. "
                + (wording.skipped_files(others) if others else
                   "Go back to the start to choose a different folder."),
                "There are no videos there")
            self.show_page(self.error)
            self.error.again.setFocus()
        self.check_finished.emit()

    def closeEvent(self, event) -> None:
        """Stop anything that is still running before the window closes."""
        if not self._list_can_go():
            event.ignore()
            return
        self.closing = True
        for worker in (self.worker, self.many):
            if worker is not None:
                worker.stop()
                worker.wait()
        self.review.player.stop()
        self.previews.stop()
        event.accept()


def _file_name(name: str, ending: str) -> str:
    """Turn a name into a file name that Windows and Mac allow."""
    safe = "".join("-" if c in '\\/:*?"<>|' else c for c in name).strip(" .")
    return f"{safe or 'Assignment'}{ending}"


def _dropped_files(event) -> list[str]:
    return [url.toLocalFile() for url in event.mimeData().urls() if url.isLocalFile()]
