"""The results: the video and its timeline on the left, what to do on the right."""

from collections.abc import Callable
from functools import partial
from pathlib import Path

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QImage
from PySide6.QtMultimediaWidgets import QVideoWidget
from PySide6.QtWidgets import (
    QButtonGroup, QFrame, QGridLayout, QHBoxLayout, QLabel, QScrollArea, QSplitter,
    QStackedWidget, QVBoxLayout, QWidget,
)

from video_qc.compare import comparable, fixed
from video_qc.core.specs import SpecResult
from video_qc.core.units import clock
from video_qc.scan import Report
from video_qc.ui import wording
from video_qc.ui.icon import sign
from video_qc.ui.picture import Picture
from video_qc.ui.player import Player
from video_qc.ui.timeline import Timeline
from video_qc.ui.widgets import (
    Row, button, set_look, text, time_links, tone_mark, tone_text,
)

# With only a few problems, filters are one more thing to look at.
WORTH_FILTERING = 7
RUN_UP = 2.0  # seconds to play before a problem, so people notice it start
LAST_PICTURE = 0.05  # seconds before the end, just over a frame at 24 fps
FIRST_LOOK = 0.1  # how far in to look when nothing is wrong


class Issue(QFrame):
    """One problem or note. Its explanation shows when it is open."""

    def __init__(self, card: wording.Card, picked=None, close=None, label: str = "",
                 turn: tuple[str, Callable[[], None]] | None = None):
        """picked and close are what to do when someone opens it, or closes it again.

        turn is the words and action of a button that dismisses it, or undoes that.
        """
        super().__init__()
        self.setObjectName("issue")
        self.card = card
        self.is_open = False
        words = label or wording.LEVELS[card.level]
        inside = QHBoxLayout()
        inside.setContentsMargins(16, 9, 16, 9)
        inside.setSpacing(12)
        dismissed = label == wording.DISMISSED
        inside.addWidget(tone_mark("note" if dismissed else card.level))
        middle = QVBoxLayout()
        middle.setSpacing(1)
        middle.addWidget(text(card.title, "strong"))
        middle.addWidget(tone_text(words, "quiet" if dismissed else card.level))
        inside.addLayout(middle, stretch=1)
        if card.at and picked:
            at = text(card.at, "soft")
            at.setWordWrap(False)
            inside.addWidget(at)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        self.row = None
        if picked is None:
            layout.addLayout(inside)
            return
        self.row = Row()
        self.row.setLayout(inside)
        for part in self.row.findChildren(QWidget):
            part.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        place = f", {card.at}" if card.at else ""
        self.row.setAccessibleName(f"{card.title}{place}")
        self.row.setAccessibleDescription(words)
        self.row.clicked.connect(lambda: close() if self.is_open else picked())
        layout.addWidget(self.row)

        self.more = QWidget()
        more = QVBoxLayout(self.more)
        more.setContentsMargins(46, 0, 18, 16)
        more.setSpacing(8)
        more.addWidget(text(card.why, "soft"))
        more.addWidget(text(card.how))
        if len(card.places) > 1:
            more.addWidget(time_links(card.places, picked))
        if card.timecode:
            code = text(f"{card.timecode} in your editor", "softSmall")
            code.setToolTip("Hours, minutes, seconds and frames, if your timeline "
                            "starts at zero")
            more.addWidget(code)
        if turn:
            self.turn = button(*turn, name="small")
            self.turn.setAccessibleName(f"{turn[0]}: {card.title}{place}")
            more.addWidget(self.turn, alignment=Qt.AlignmentFlag.AlignLeft)
        self.more.hide()
        layout.addWidget(self.more)

    def set_open(self, is_open: bool) -> None:
        self.is_open = is_open
        self.more.setVisible(is_open)
        set_look(self, "open", "true" if is_open else "false")


class ReviewPage(QWidget):
    look = Signal(float)  # someone wants to see the picture at this time
    changed = Signal(object)  # the report, after something is dismissed or restored

    def __init__(self, check_new_version, start_over, back_to_list):
        super().__init__()
        self.setObjectName("page")
        self.check_new_version, self.start_over = check_new_version, start_over
        self.back_to_list = back_to_list
        self.go_on = start_over  # what the main button does
        self.duration = 0.0
        self.path: Path | None = None
        self.run_up = 0.0
        self.issues: list[Issue] = []

        self.picture = Picture()  # while it is paused
        self.video = QVideoWidget()  # while it plays
        self.video.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.screen = QStackedWidget()
        self.screen.addWidget(self.picture)
        self.screen.addWidget(self.video)
        self.time = text(name="soft")
        self.time.setWordWrap(False)
        self.timeline = Timeline()
        self.timeline.moved.connect(self._moved)
        self.timeline.picked.connect(self.pick)
        self.timeline.play_pressed.connect(self.play_or_pause)
        self.play = button("Play", self.play_or_pause)
        self.play.setFixedWidth(116)
        self.player = Player(self.video, self)
        self.player.started.connect(lambda: self.screen.setCurrentWidget(self.video))
        self.player.paused.connect(self.picture.show_image)
        self.player.moved.connect(self._played_to)
        self.player.changed.connect(self._show_playing)
        self.player.failed.connect(lambda: self.picture.show_words(
            "This video can't be played here. Its file may have moved."))
        self._show_playing(False)
        deck = QFrame()
        deck.setObjectName("panel")
        controls = QVBoxLayout(deck)
        controls.setContentsMargins(14, 12, 14, 8)
        controls.setSpacing(6)
        line = QHBoxLayout()
        line.setSpacing(14)
        line.addWidget(self.play)
        line.addWidget(self.time)
        line.addStretch()
        controls.addLayout(line)
        controls.addWidget(self.timeline)
        left = QWidget()
        watching = QVBoxLayout(left)
        watching.setContentsMargins(0, 0, 6, 0)
        watching.setSpacing(12)
        watching.addWidget(self.screen, stretch=1)
        watching.addWidget(deck)

        self.mark = tone_mark("ok", 26)
        self.title = text(name="heading")
        self.words = text(name="soft")
        self.filters = QWidget()
        self.filter_row = QHBoxLayout(self.filters)
        self.filter_row.setContentsMargins(0, 6, 0, 0)
        self.filter_row.setSpacing(4)
        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setMinimumHeight(40)  # leaves room for the video details
        self.scroll.setHorizontalScrollBarPolicy(
            Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.scroll.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.main = button("", self._go_on, main=True)

        panel = QFrame()
        panel.setObjectName("panel")
        panel.setMinimumWidth(310)
        top = QVBoxLayout()
        top.setContentsMargins(18, 16, 18, 14)
        top.setSpacing(4)
        for part in (self.mark, self.title, self.words, self.filters):
            top.addWidget(part)
        foot = QFrame()
        foot.setObjectName("foot")
        bottom = QVBoxLayout(foot)
        bottom.setContentsMargins(16, 6, 16, 14)
        bottom.setSpacing(10)
        self.details = QVBoxLayout()
        bottom.addLayout(self.details)
        bottom.addWidget(self.main)
        reading = QVBoxLayout(panel)
        reading.setContentsMargins(0, 0, 0, 0)
        reading.setSpacing(0)
        reading.addLayout(top)
        reading.addWidget(self.scroll, stretch=1)
        reading.addWidget(foot)
        right = QWidget()
        beside = QVBoxLayout(right)
        beside.setContentsMargins(6, 0, 0, 0)
        beside.addWidget(panel)

        self.split = QSplitter()
        self.split.setChildrenCollapsible(False)
        self.split.setHandleWidth(4)
        self.split.addWidget(left)
        self.split.addWidget(right)
        self.split.setStretchFactor(0, 1)
        self.split.setStretchFactor(1, 0)
        self.split.setSizes([800, 380])
        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 4, 20, 20)
        layout.addWidget(self.split)

    # Showing results

    def show_report(self, report: Report, before: Report | None = None,
                    in_list: bool = False) -> None:
        """Show what was found. before is an older version, to compare with.

        in_list means this is one of many videos, so the way on is back to the list.
        """
        self.shown = report, before, in_list
        info = report.info
        cards = wording.problems(report)
        cards.sort(key=lambda card: card.level != "fix")  # stays in time order
        fixes = sum(card.level == "fix" for card in cards)
        checks = len(cards) - fixes
        problems = len(cards)
        cards += wording.describe_all(report.notes, info)
        aside = wording.describe_all(report.set_aside, info)

        gone = fixed(before, report) if before else []
        earlier = wording.count(comparable(before, report)) if before else 0
        if not problems and wording.count(gone) < earlier:
            earlier = 0  # some couldn't be looked at, so don't say they are fixed
        title, words = wording.headline(
            fixes, checks, report.assignment is not None, earlier,
            before.info.path.name if before else "", len(aside))
        self.title.setText(title)
        self.words.setText(words)
        self.mark.setVisible(not problems)
        words, self.go_on = (
            ("Back to the list", self.back_to_list) if in_list else
            ("Check a new version", self.check_new_version) if problems else
            ("Check another video", self.start_over))
        self.main.setText(words)

        self.player.stop()
        self.path = info.path
        self.duration = info.duration or 0.0
        self.picture.show_image(QImage())
        self.timeline.show_video(self.duration, cards)
        self._fill(report, cards, aside, gone, before)
        self._show_filters(cards)
        if problems:
            self.pick(0)
        else:
            self._see(self.duration * FIRST_LOOK)

    def _dismiss(self, card: wording.Card) -> None:
        self._change(self.shown[0].dismiss(card.findings))

    def _restore(self, card: wording.Card) -> None:
        self._change(self.shown[0].restore(card.findings))

    def _change(self, report: Report) -> None:
        """Show the results again, and tell whoever keeps them."""
        _, before, in_list = self.shown
        wave = self.timeline.wave
        self.show_report(report, before, in_list)
        if wave:
            self.timeline.show_wave(wave)
        self.changed.emit(report)
        # The button that was pressed is gone, so give the keyboard somewhere to be.
        (self.issues[0].row if self.issues else self.main).setFocus()

    def _fill(self, report, cards, aside, gone, before) -> None:
        content = QWidget()
        content.setObjectName("list")
        items = QVBoxLayout(content)
        items.setContentsMargins(0, 0, 0, 0)
        items.setSpacing(0)
        self.issues = []
        self.headings: list[tuple[QLabel, list[Issue]]] = []
        parts = [(words, [card for card in cards if card.level == level], "")
                 for level, words in wording.HEADINGS.items()]
        parts.append((wording.DISMISSED, aside, wording.DISMISSED))
        for words, some, label in parts:
            if not some:
                continue
            heading = text(f"{words} ({len(some)})", "part")
            items.addWidget(heading)
            made = []
            for card in some:
                number = len(self.issues)
                turn = None
                if label:
                    turn = "Put it back", partial(self._restore, card)
                elif card.level != "note" and card.findings:
                    turn = "Dismiss, it's fine", partial(self._dismiss, card)
                issue = Issue(card, partial(self.pick, number), self.close_issue, label,
                              turn)
                self.issues.append(issue)
                made.append(issue)
                items.addWidget(issue)
            self.headings.append((heading, made))
        unmet = [problem for problem in gone if isinstance(problem, SpecResult)]
        for card in (*map(wording.describe_unmet, unmet), *wording.describe_all(
                [problem for problem in gone if problem not in unmet],
                before.info if before else report.info)):
            items.addWidget(Issue(_as_fixed(card)))
        items.addStretch()
        while self.details.count():
            self.details.takeAt(0).widget().deleteLater()
        self.details.addWidget(_details(report))
        self.scroll.setWidget(content)  # this also removes the last results

    def _show_filters(self, cards: list[wording.Card]) -> None:
        while self.filter_row.count():
            old = self.filter_row.takeAt(0).widget()
            if old is not None:
                old.deleteLater()
        groups = [name for name in (wording.PICTURE, wording.SOUND, wording.ASSIGNMENT)
                  if any(card.group == name for card in cards)]
        useful = len(cards) >= WORTH_FILTERING and len(groups) > 1
        self.filters.setVisible(useful)
        if not useful:
            return
        self.choices = QButtonGroup(self.filters)
        for name in ("All", *groups):
            choice = button(name, lambda name=name: self._filter(name), name="filter")
            choice.setCheckable(True)
            choice.setChecked(name == "All")
            self.choices.addButton(choice)
            self.filter_row.addWidget(choice)
        self.filter_row.addStretch()

    def _filter(self, group: str) -> None:
        for issue in self.issues:
            issue.setVisible(group in ("All", issue.card.group))
        for heading, issues in self.headings:
            heading.setVisible(any(not issue.isHidden() for issue in issues))

    # Looking around

    def pick(self, number: int, seconds: float | None = None) -> None:
        """Open a problem, and go to it on the timeline.

        seconds is one of its places, if it happens more than once.
        """
        for other, issue in enumerate(self.issues):
            issue.set_open(other == number)
        issue = self.issues[number]
        issue.show()  # a filter may be hiding it
        if seconds is None:
            seconds = issue.card.seconds
        if seconds is not None and self.player.playing:
            self._see(max(seconds - RUN_UP, 0.0))
        elif seconds is not None:
            self._see(seconds, issue.card.caption)
            self.run_up = RUN_UP
        elif self.picture.image.isNull():
            self._see(self.duration * FIRST_LOOK)
        self.timeline.go_to(self.timeline.now, number)

    def close_issue(self) -> None:
        """Close the open problem. The picture stays where it is."""
        for issue in self.issues:
            issue.set_open(False)
        self.timeline.go_to(self.timeline.now)

    # Playing

    def play_or_pause(self) -> None:
        if self.player.playing:
            self.player.stop()
            return
        begin = max(self.timeline.now - self.run_up, 0.0)
        if self.duration - begin < 0.2:  # at the end, so start over
            begin = 0.0
        self.run_up = 0.0
        self.picture.show_words("")
        self.player.play(self.path, begin)

    def show_still(self, image: QImage) -> None:
        if self.player.showing:  # it can arrive after the video has started
            return
        if image.isNull():  # keep the last one, as black would look like a mistake
            return
        if self.screen.currentWidget() is self.video:
            self.player.fill(image)
        else:
            self.picture.show_image(image)

    def _show_playing(self, playing: bool) -> None:
        if not playing:
            self.screen.setCurrentWidget(self.picture)
        self.play.setText("Pause" if playing else "Play")
        self.play.setIcon(sign("pause" if playing else "play"))

    def _played_to(self, seconds: float) -> None:
        self.timeline.go_to(seconds, self.timeline.open)
        self._show_time(seconds)

    def _show_time(self, seconds: float) -> None:
        self.time.setText(f"{clock(seconds)} of {clock(self.duration)}")

    def hideEvent(self, event) -> None:
        self.player.stop()
        super().hideEvent(event)

    def _moved(self, seconds: float) -> None:
        self._see(seconds)

    def _see(self, seconds: float, words: str = "") -> None:
        if self.player.playing:
            self.player.seek(seconds)
        self.run_up = 0.0
        self.timeline.go_to(seconds)
        self._show_time(seconds)
        # A still comes much sooner than the video can carry on from there.
        self.picture.show_words(words)
        # There is no picture at the exact end, only just before it.
        self.look.emit(max(min(seconds, self.duration - LAST_PICTURE), 0.0))

    def _go_on(self) -> None:
        self.go_on()


def _as_fixed(card: wording.Card) -> wording.Card:
    return wording.Card("ok", card.group, card.title, card.why, card.how)


def _details(report: Report) -> QWidget:
    """Facts about the file. Closed until someone wants them."""
    box = QWidget()
    layout = QVBoxLayout(box)
    layout.setContentsMargins(0, 0, 0, 0)
    layout.setSpacing(4)
    facts = QWidget()
    facts.setObjectName("list")
    grid = QGridLayout(facts)
    grid.setContentsMargins(10, 0, 0, 4)
    grid.setHorizontalSpacing(20)
    grid.setColumnStretch(1, 1)
    matches = {name for name, _ in map(wording.describe_met, report.met)}
    # "Sound" covers two rules. Having sound doesn't make mono match stereo.
    matches -= {wording.details_row(result) for result in report.unmet}
    rows = wording.details(report.info, report.measured)
    matching = sum(name in matches for name, _ in rows)
    for number, (name, value) in enumerate(rows):
        label = text(name, "softSmall")
        label.setWordWrap(False)
        if name in matches:
            value = f"{value}, matches the assignment"
        grid.addWidget(label, number, 0)
        grid.addWidget(text(value, "small"), number, 1)
    # In a small window there isn't room for all of them.
    scroll = QScrollArea()
    scroll.setWidgetResizable(True)
    scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
    scroll.setFocusPolicy(Qt.FocusPolicy.NoFocus)
    scroll.setMinimumHeight(40)
    scroll.setWidget(facts)
    scroll.hide()

    def turn():
        scroll.setVisible(scroll.isHidden())
        opener.setIcon(sign("closed" if scroll.isHidden() else "open"))

    words = "Video details"
    if matching:
        words += (f" ({matching} {'matches' if matching == 1 else 'match'} "
                  "the assignment)")
    opener = button(words, turn, name="plain")
    opener.setIcon(sign("closed"))
    layout.addWidget(opener, alignment=Qt.AlignmentFlag.AlignLeft)
    layout.addWidget(scroll)
    return box
