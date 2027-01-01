"""Shows many videos at once: which ones need a look, and which ones don't."""

from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QButtonGroup, QFrame, QHBoxLayout, QProgressBar, QScrollArea, QVBoxLayout, QWidget,
)

from video_qc.batch import Result, explain_unexpected
from video_qc.ui import wording
from video_qc.ui.widgets import (
    FileName, Mark, Row, button, set_look, set_tone, text, tone_text,
)

STEPS = 1000


class VideoRow(Row):
    """One video. It can be opened once it has been checked."""

    def __init__(self, name: str, picked):
        super().__init__()
        self.name = name
        self.level = ""  # one of wording.LEVELS, once it is checked
        self.mark = Mark(lambda painter, place: None, 18)
        self.status = tone_text("", "", "small")
        self.status.setWordWrap(True)
        middle = QVBoxLayout()
        middle.setSpacing(1)
        middle.addWidget(FileName(name))
        middle.addWidget(self.status)
        inside = QHBoxLayout(self)
        inside.setContentsMargins(16, 9, 16, 9)
        inside.setSpacing(12)
        inside.addWidget(self.mark)
        inside.addLayout(middle, stretch=1)
        for part in self.findChildren(QWidget):
            part.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self.clicked.connect(lambda: picked(self))
        self.setEnabled(False)
        self.say("Waiting")

    def say(self, words: str, level: str = "") -> None:
        self.level = level
        self.status.setText(words)
        set_look(self.status, "tone", level or "quiet")
        if level:
            set_tone(self.mark, level)
        self.setAccessibleName(f"{self.name}, {words}")


class BatchPage(QWidget):
    def __init__(self, stop, open_report, save):
        super().__init__()
        self.setObjectName("page")
        self.open_report = open_report
        self.rows: list[VideoRow] = []
        self.paths: list[Path] = []
        self.results: list[Result | None] = []
        self.opened: VideoRow | None = None  # the last one someone looked at
        self.saved = False  # as a report, the way the list is now
        self.skipped = 0  # files that could be videos, but were not checked

        self.title = text(name="title")
        self.words = text(name="soft")
        self.others = text(name="soft")  # how many files were not checked
        self.stop = button("Stop", stop)
        self.save = button("Save report", save)
        self.bar = QProgressBar()
        self.bar.setTextVisible(False)
        self.bar.setFixedHeight(10)
        self.bar.setAccessibleName("Progress")
        self.filters = QWidget()
        filters = QHBoxLayout(self.filters)
        filters.setContentsMargins(0, 0, 0, 0)
        filters.setSpacing(4)
        self.all = button("All", lambda: self._filter(False), name="filter")
        self.needed = button("", lambda: self._filter(True), name="filter")
        self.choices = QButtonGroup(self.filters)
        for choice in (self.all, self.needed):
            choice.setCheckable(True)
            self.choices.addButton(choice)
            filters.addWidget(choice)
        filters.addStretch()
        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setHorizontalScrollBarPolicy(
            Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.scroll.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        panel = QFrame()
        panel.setObjectName("panel")
        listing = QVBoxLayout(panel)
        listing.setContentsMargins(0, 8, 0, 8)
        listing.addWidget(self.scroll)

        content = QWidget()
        content.setMaximumWidth(860)
        layout = QVBoxLayout(content)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(12)
        top = QHBoxLayout()
        heading = QVBoxLayout()
        heading.setSpacing(4)
        heading.addWidget(self.title)
        heading.addWidget(self.words)
        heading.addWidget(self.others)
        top.addLayout(heading, stretch=1)
        for made in (self.stop, self.save):
            top.addWidget(made, alignment=Qt.AlignmentFlag.AlignTop)
        layout.addLayout(top)
        layout.addWidget(self.bar)
        layout.addWidget(self.filters)
        layout.addWidget(panel, stretch=1)
        outside = QHBoxLayout(self)
        outside.setContentsMargins(20, 4, 20, 20)
        outside.addWidget(content)

    @property
    def checked(self) -> int:
        return sum(result is not None for result in self.results)

    def begin(self) -> None:
        """Get ready, while the videos are still being found.

        The last list is only put out of sight. It is replaced once there are videos
        to show, so that a folder without any can't wipe a whole class.
        """
        if self.rows:
            self.scroll.widget().hide()
        self.title.setText("Looking for videos")
        self.words.setText("")
        self.others.hide()
        self.bar.setRange(0, 0)
        self.bar.show()
        self.stop.setText("Stop")
        self.stop.show()
        self.save.hide()
        self.filters.hide()

    def show_videos(self, videos: list[tuple[Path, str]], skipped: int = 0) -> None:
        self.skipped = skipped
        self.paths = [path for path, _ in videos]
        self.results = [None] * len(videos)
        self.opened = None
        self.saved = False
        self.rows = [VideoRow(name, self._pick) for _, name in videos]
        content = QWidget()
        content.setObjectName("list")
        items = QVBoxLayout(content)
        items.setContentsMargins(0, 0, 0, 0)
        items.setSpacing(0)
        for row in self.rows:
            items.addWidget(row)
        items.addStretch()
        self.scroll.setWidget(content)  # this also removes the last list

    def show_progress(self, number: int, fraction: float) -> None:
        row = self.rows[number]
        if fraction == 0:
            row.say("Checking")
            # Follow along, unless someone has scrolled away to read the list.
            if number == 0 or not self.rows[number - 1].visibleRegion().isEmpty():
                self.scroll.ensureWidgetVisible(row)
            self.title.setText(f"Checking {number + 1} of {len(self.rows)}")
            self.words.setText("You can open a video as soon as it is done.")
        self.bar.setRange(0, STEPS)
        self.bar.setValue(int((number + fraction) / len(self.rows) * STEPS))

    def show_result(self, number: int, result: Result) -> None:
        try:
            words = wording.batch_result(result)
        except Exception as error:  # one video must not leave the list waiting
            result = explain_unexpected(error)
            words = wording.batch_result(result)
        self.results[number] = result
        row = self.rows[number]
        row.say(*words)
        row.setEnabled(not isinstance(result, str))

    def change(self, report: Result) -> None:
        """The video that is open has something dismissed or put back."""
        self.saved = False  # a report saved before this no longer says the same
        self.show_result(self.rows.index(self.opened), report)
        if not self.stop.isVisibleTo(self):  # they have all been checked
            self._sum_up()

    def end(self) -> None:
        for row, result in zip(self.rows, self.results):
            if result is None:
                row.say("Not checked")
        self.bar.hide()
        self.stop.hide()
        self.save.show()
        self._sum_up()

    def restore(self) -> None:
        """No new list came after all, so show the last one again."""
        if self.rows:
            self.scroll.widget().show()
            self.end()

    def _sum_up(self) -> None:
        levels = [row.level for row, result in zip(self.rows, self.results)
                  if result is not None]
        failed = sum(isinstance(result, str) for result in self.results)
        title, words = wording.batch_headline(
            len(self.rows), len(levels), levels.count("fix") - failed,
            levels.count("check"), failed)
        self.title.setText(title)
        self.words.setText(words)
        self.others.setText(wording.skipped_files(self.skipped))
        self.others.setVisible(self.skipped > 0)
        needed = len(levels) - levels.count("ok")
        self.needed.setText(f"Needs a look ({needed})")
        self.filters.setVisible(0 < needed < len(self.rows))
        self.all.setChecked(True)
        self._filter(False)

    @property
    def videos(self) -> list[tuple[str, Result | None]]:
        return [(row.name, result) for row, result in zip(self.rows, self.results)]

    def focus_row(self) -> None:
        """Go to the video that was just open, or the first that needs a look."""
        if self.opened:
            self.opened.setFocus()
            return
        ready = [row for row in self.rows if row.isEnabled()]
        for row in [row for row in ready if row.level != "ok"] or ready:
            row.setFocus()
            return

    def _filter(self, only_needed: bool) -> None:
        for row in self.rows:
            row.setVisible(not only_needed or row.level in ("fix", "check"))

    def _pick(self, row: VideoRow) -> None:
        self.opened = row
        self.open_report(self.results[self.rows.index(row)])
