"""Small building blocks that every page of the window uses."""

from collections.abc import Callable
from pathlib import Path

from PySide6.QtCore import QPointF, QRectF, QSize, Qt
from PySide6.QtGui import QColor, QFontMetrics, QPainter, QPen
from PySide6.QtWidgets import (
    QCheckBox, QComboBox, QLabel, QPushButton, QSizePolicy, QStyle,
    QStyleOptionButton, QWidget,
)

from video_qc.core.units import clock
from video_qc.ui.icon import paint_logo, paint_tone
from video_qc.ui.style import ACCENT_BRIGHT, INK, ON_ACCENT


def text(words: str = "", name: str = "") -> QLabel:
    """A label that wraps, and never treats a file name as formatting."""
    label = QLabel(words)
    label.setTextFormat(Qt.TextFormat.PlainText)
    label.setWordWrap(True)
    label.setObjectName(name)
    label.setIndent(0)
    return label


def time_links(places: tuple[float, ...], go: Callable[[float], None]) -> QLabel:
    """Times to click on, or to reach with the Tab key."""
    label = QLabel(", ".join(
        f'<a style="color: {ACCENT_BRIGHT}" href="{seconds}">{clock(seconds)}</a>'
        for seconds in places))
    label.setTextFormat(Qt.TextFormat.RichText)
    label.setWordWrap(True)
    label.setTextInteractionFlags(Qt.TextInteractionFlag.LinksAccessibleByMouse
                                  | Qt.TextInteractionFlag.LinksAccessibleByKeyboard)
    label.linkActivated.connect(lambda link: go(float(link)))
    return label


def tone_text(words: str, tone: str, name: str = "small") -> QLabel:
    """Words in the color of a problem, a note or a success."""
    label = text(words, name)
    label.setWordWrap(False)
    label.setProperty("tone", tone)
    return label


class Mark(QWidget):
    """A small drawing that stays sharp at any screen size."""

    def __init__(self, paint: Callable[[QPainter, QRectF], None], size: int):
        super().__init__()
        self.paint = paint
        self.setFixedSize(size, size)

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        self.paint(painter, QRectF(self.rect()))
        painter.end()


def tone_mark(tone: str, size: int = 18) -> Mark:
    """The icon that goes with those words."""
    return Mark(lambda painter, place: paint_tone(painter, tone, place), size)


def logo_mark(size: int) -> Mark:
    return Mark(paint_logo, size)


def button(words: str, action, main: bool = False, name: str = "") -> QPushButton:
    made = QPushButton(words)
    made.setObjectName("main" if main else name)
    made.setCursor(Qt.CursorShape.PointingHandCursor)
    made.setAutoDefault(True)  # lets the Enter key press it
    made.clicked.connect(lambda: action())
    return made


def set_tone(mark: Mark, tone: str) -> None:
    """Change which icon a mark shows."""
    mark.paint = lambda painter, place: paint_tone(painter, tone, place)
    mark.update()


class Row(QPushButton):
    """A button with a layout inside, which grows if the words wrap."""

    def __init__(self):
        super().__init__()
        self.setObjectName("row")
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setAutoDefault(True)  # lets the Enter key press it, like other buttons
        policy = self.sizePolicy()
        policy.setHeightForWidth(True)
        # Buttons normally refuse to be narrower than their words.
        policy.setHorizontalPolicy(QSizePolicy.Policy.Preferred)
        self.setSizePolicy(policy)

    def sizeHint(self) -> QSize:
        return self.layout().sizeHint()

    def minimumSizeHint(self) -> QSize:
        return self.layout().minimumSize()

    def hasHeightForWidth(self) -> bool:
        return True

    def heightForWidth(self, width: int) -> int:
        return self.layout().totalHeightForWidth(width)


def set_look(widget: QWidget, name: str, value: str) -> None:
    """Change a property that the style sheet uses, and redraw."""
    widget.setProperty(name, value)
    # What is inside can depend on it too, such as the title in a banner.
    for part in (widget, *widget.findChildren(QWidget)):
        part.style().unpolish(part)
        part.style().polish(part)


def show_file_name(label: QLabel, path: str, width: int) -> None:
    """Shorten a long name in the middle. Hovering shows all of it."""
    name = Path(path).name
    label.setWordWrap(False)
    label.setText(QFontMetrics(label.font()).elidedText(
        name, Qt.TextElideMode.ElideMiddle, width))
    label.setToolTip(name)


class FileName(QLabel):
    """A file name that shortens in the middle when there isn't room for it."""

    def __init__(self, name: str):
        super().__init__()
        self.name = name
        self.setTextFormat(Qt.TextFormat.PlainText)
        self.setObjectName("strong")
        self.setToolTip(name)

    def minimumSizeHint(self) -> QSize:
        return QSize(60, super().minimumSizeHint().height())

    def sizeHint(self) -> QSize:
        return QSize(self.fontMetrics().horizontalAdvance(self.name) + 4,
                     self.fontMetrics().height())

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        self.setText(self.fontMetrics().elidedText(
            self.name, Qt.TextElideMode.ElideMiddle, self.width()))


class DropDown(QComboBox):
    """A list to pick from. The style sheet removes the arrow, so draw our own."""

    def paintEvent(self, event) -> None:
        super().paintEvent(event)
        x, y = self.width() - 20, self.height() / 2
        _draw_line(self, INK, (x - 5, y - 2), (x, y + 3), (x + 5, y - 2))


class CheckBox(QCheckBox):
    """A box to tick. The style sheet removes the tick, so draw our own."""

    def paintEvent(self, event) -> None:
        super().paintEvent(event)
        if self.isChecked():
            option = QStyleOptionButton()
            self.initStyleOption(option)
            box = self.style().subElementRect(
                QStyle.SubElement.SE_CheckBoxIndicator, option, self).toRectF()
            x, y = box.center().x(), box.center().y()
            _draw_line(self, ON_ACCENT, (x - 5, y), (x - 1.5, y + 4), (x + 5, y - 4))


def _draw_line(widget: QWidget, color: str, *points: tuple[float, float]) -> None:
    painter = QPainter(widget)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    painter.setPen(QPen(QColor(color), 2, Qt.PenStyle.SolidLine,
                        Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
    painter.drawPolyline([QPointF(x, y) for x, y in points])
    painter.end()
