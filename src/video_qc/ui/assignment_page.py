"""The form a teacher fills in to make an assignment."""

from fractions import Fraction

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QGridLayout, QHBoxLayout, QLineEdit, QScrollArea, QVBoxLayout, QWidget,
)

from video_qc.core.assignment import LONGEST_NAME, Assignment
from video_qc.core.specs import ExpectedSpecs, format_loudness_range
from video_qc.core.units import (
    clock, format_channels, format_peak, format_rate, format_resolution, format_shape,
    parse_frame_rate, parse_length,
)
from video_qc.ui.widgets import CheckBox, DropDown, button, text

ANY = "Anything is fine"
SIZES = {
    "1920 x 1080 (wide, Full HD)": (1920, 1080),
    "1280 x 720 (wide, HD)": (1280, 720),
    "3840 x 2160 (wide, 4K)": (3840, 2160),
    "1080 x 1920 (tall, for phones)": (1080, 1920),
    # A fraction is a shape instead of a size.
    "Any size, 16:9 (wide)": Fraction(16, 9),
    "Any size, 9:16 (tall, for phones)": Fraction(9, 16),
    "Any size, 1:1 (square)": Fraction(1),
}
RATES = {
    format_rate(rate): rate
    for rate in map(parse_frame_rate, ("23.976", "24", "25", "29.97", "30", "60"))
}
CHANNELS = {"Stereo": 2, "Mono": 1}
# Every website and TV station has its own rules, so these are common starting points.
LOUDNESS = {
    "For many websites (about -14 LUFS)": (-16, -12),
    "For many podcasts (about -16 LUFS)": (-18, -14),
    "For American TV (about -24 LUFS)": (-26, -22),
}
PEAKS = {"-1 dB or lower": -1, "-2 dB or lower": -2}


class AssignmentPage(QWidget):
    def __init__(self, save, cancel):
        super().__init__()
        self.setObjectName("page")
        self.name = QLineEdit()
        self.name.setMaxLength(LONGEST_NAME)
        self.shortest = _length_box("Shortest length")
        self.longest = _length_box("Longest length")
        self.size = DropDown()
        self.rate = DropDown()
        self.channels = DropDown()
        self.loudness = DropDown()
        self.peak = DropDown()
        self.no_bars = CheckBox("No black bars around the picture")
        self.sound = CheckBox("The video must have sound")
        self.problem = text(name="strong")
        self.problem.setProperty("tone", "fix")
        self.save = button("Save assignment file", save, main=True)
        self.cancel = button("Cancel", cancel)

        length = QHBoxLayout()
        length.setSpacing(12)
        length.addWidget(self.shortest)
        between = text("to", "soft")
        between.setWordWrap(False)
        length.addWidget(between)
        length.addWidget(self.longest)
        length.addStretch()

        form = QGridLayout()
        form.setHorizontalSpacing(24)
        form.setVerticalSpacing(14)
        form.setColumnStretch(1, 1)
        rows = [("Name", self.name), ("Length", length),
                ("Picture size", self.size), ("Frame rate", self.rate),
                ("Mono or stereo", self.channels), ("Loudness", self.loudness),
                ("Highest peak", self.peak)]
        for number, (words, field) in enumerate(rows):
            label = text(words)
            label.setWordWrap(False)
            form.addWidget(label, number, 0)
            if isinstance(field, QWidget):
                field.setAccessibleName(words)
                form.addWidget(field, number, 1)
            else:
                form.addLayout(field, number, 1)
        form.addWidget(self.no_bars, len(rows), 1)
        form.addWidget(self.sound, len(rows) + 1, 1)

        buttons = QHBoxLayout()
        buttons.addWidget(self.save)
        buttons.addWidget(self.cancel)
        buttons.addStretch()

        content = QWidget()
        content.setMaximumWidth(640)
        whole = QWidget()
        whole.setObjectName("page")
        middle = QHBoxLayout(whole)
        middle.setContentsMargins(20, 12, 20, 20)
        middle.addWidget(content)
        scroll = QScrollArea()  # for small windows
        scroll.setWidgetResizable(True)
        scroll.setWidget(whole)
        outside = QVBoxLayout(self)
        outside.setContentsMargins(0, 0, 0, 0)
        outside.addWidget(scroll)
        layout = QVBoxLayout(content)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(10)
        layout.addWidget(text("Set up an assignment", "title"))
        layout.addWidget(text(
            "Choose what every video should match, then share the file with your "
            "class. If something doesn't matter, leave it as it is.", "soft"))
        layout.addSpacing(12)
        layout.addLayout(form)
        layout.addSpacing(8)
        layout.addWidget(self.problem)
        layout.addLayout(buttons)
        layout.addStretch()

    def begin(self, assignment: Assignment | None) -> None:
        """Start blank, or from an assignment that is already open."""
        expected = assignment.expected if assignment else ExpectedSpecs()
        self.name.setText(assignment.name if assignment else "")
        for box, seconds in ((self.shortest, expected.shortest),
                             (self.longest, expected.longest)):
            box.setText("" if seconds is None else clock(seconds))
        _fill(self.size, SIZES, expected.resolution or expected.shape, _size)
        _fill(self.rate, RATES, expected.frame_rate, format_rate)
        _fill(self.channels, CHANNELS, expected.channels, format_channels)
        _fill(self.loudness, LOUDNESS, expected.loudness,
              lambda levels: format_loudness_range(*levels))
        _fill(self.peak, PEAKS, expected.highest_peak,
              lambda level: f"{format_peak(level)} or lower")
        self.no_bars.setChecked(expected.no_bars)
        self.sound.setChecked(expected.needs_sound)
        self.show_problem("")
        self.name.setFocus()

    def assignment(self) -> Assignment:
        """What the form says. Raises a ValueError with a message to show."""
        def length(box):
            return parse_length(box.text()) if box.text().strip() else None

        size = self.size.currentData()
        is_shape = isinstance(size, Fraction)
        return Assignment(
            " ".join(self.name.text().split()),
            ExpectedSpecs(
                resolution=None if is_shape else size,
                shape=size if is_shape else None,
                no_bars=self.no_bars.isChecked(),
                frame_rate=self.rate.currentData(),
                shortest=length(self.shortest),
                longest=length(self.longest),
                needs_sound=self.sound.isChecked(),
                loudness=self.loudness.currentData(),
                highest_peak=self.peak.currentData(),
                channels=self.channels.currentData(),
            ),
        )

    def show_problem(self, message: str) -> None:
        self.problem.setText(message)
        self.problem.setVisible(bool(message))


def _size(size: tuple[int, int] | Fraction) -> str:
    return (f"Any size, {format_shape(size)}" if isinstance(size, Fraction)
            else format_resolution(*size))


def _length_box(name: str) -> QLineEdit:
    box = QLineEdit()
    box.setPlaceholderText("like 1:30")
    box.setAccessibleName(name)
    box.setFixedWidth(110)
    box.setAlignment(Qt.AlignmentFlag.AlignCenter)
    return box


def _fill(box: DropDown, choices: dict, chosen, describe) -> None:
    box.clear()
    box.addItem(ANY, None)
    for words, value in choices.items():
        box.addItem(words, value)
    if chosen is not None and chosen not in choices.values():
        # The file asks for something that isn't on our list. Keep it.
        box.addItem(describe(chosen), chosen)
    values = [box.itemData(number) for number in range(box.count())]
    box.setCurrentIndex(values.index(chosen))
