"""The video's timeline: a marker for each problem, the sound wave, and a line to
drag along.
"""

from dataclasses import dataclass

from PySide6.QtCore import QEvent, QPointF, QRectF, Qt, Signal
from PySide6.QtGui import QColor, QPainter, QPen
from PySide6.QtWidgets import QToolTip, QWidget

from video_qc.core.units import clock
from video_qc.media.preview import Wave
from video_qc.ui.icon import paint_tone
from video_qc.ui.style import EDGE, INK, NIGHT, RAISED
from video_qc.ui.wording import LEVELS, Card

MARGIN = 12
MARKERS = 30  # height of the row of markers
WAVE = 48
TRACK = 26
ICON = 18
APART = 34  # markers closer than this share one, so there is room for its number
SHOW = 6  # how many places to name when the mouse rests on a shared marker
NUMBER = 14  # room for that number, to the right of the icon


@dataclass(frozen=True)
class Marker:
    x: float
    level: str
    # The number of a card, and one of its places. The most serious come first.
    spots: tuple[tuple[int, float], ...]

    @property
    def area(self) -> QRectF:
        more = NUMBER if len(self.spots) > 1 else 0
        return QRectF(self.x - 14, 0, 28 + more, 28)


class Timeline(QWidget):
    moved = Signal(float)  # to a time, in seconds
    picked = Signal(int, float)  # the number of a card, and which of its places
    play_pressed = Signal()  # the space bar

    def __init__(self):
        super().__init__()
        self.setFixedHeight(MARKERS + WAVE + TRACK)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setMouseTracking(True)
        self.setAccessibleName("Timeline. Use the arrow keys to move, and space to play.")
        self.duration = 0.0
        self.now = 0.0
        self.wave: Wave | None = None
        self.cards: list[Card] = []
        self.open = -1
        self.picked_last: tuple[int, float] | None = None

    def show_video(self, duration: float, cards: list[Card]) -> None:
        self.duration, self.cards = duration, cards
        self.now, self.wave, self.open = 0.0, None, -1
        self.picked_last = None
        self.update()

    def show_wave(self, wave: Wave) -> None:
        self.wave = wave
        self.update()

    def go_to(self, seconds: float, card: int = -1) -> None:
        """Move without telling anyone, because they asked for it."""
        self.now, self.open = seconds, card
        self.update()

    def x(self, seconds: float) -> float:
        share = min(seconds / self.duration, 1.0) if self.duration else 0.0
        return MARGIN + share * (self.width() - 2 * MARGIN)

    def markers(self) -> list[Marker]:
        """What to draw, from left to right. Places that are too close share a marker."""
        places = sorted((seconds, number) for number, card in enumerate(self.cards)
                        for seconds in card.places)
        groups: list[list[tuple[int, float]]] = []
        for seconds, number in places:
            if groups and self.x(seconds) - self.x(groups[-1][0][1]) < APART:
                groups[-1].append((number, seconds))
            else:
                groups.append([(number, seconds)])
        markers = [self._marker(group) for group in groups]
        # Keeping the last one inside the window can push it into the one before.
        if len(markers) > 1 and markers[-1].x - markers[-2].x < APART:
            markers[-2:] = [self._marker(sorted(groups[-2] + groups[-1],
                                                key=lambda spot: spot[1]))]
        return markers

    def _marker(self, group: list[tuple[int, float]]) -> Marker:
        x = self.x(group[0][1])
        if len(group) > 1:  # keep its number inside the window
            x = min(x, self.width() - 14 - NUMBER)
        order = list(LEVELS)
        group.sort(key=lambda spot: order.index(self.cards[spot[0]].level))
        return Marker(x, self.cards[group[0][0]].level, tuple(group))

    def marker_at(self, point: QPointF) -> Marker | None:
        near = [marker for marker in self.markers() if marker.area.contains(point)]
        return min(near, default=None,
                   key=lambda marker: abs(marker.area.center().x() - point.x()))

    def spot_at(self, point: QPointF) -> tuple[int, float] | None:
        """Where a click goes. Clicking a shared marker again goes to its next place."""
        marker = self.marker_at(point)
        if marker is None:
            return None
        if self.picked_last in marker.spots:
            after = marker.spots.index(self.picked_last) + 1
            return marker.spots[after % len(marker.spots)]
        return marker.spots[0]

    # What people do with it

    def mousePressEvent(self, event) -> None:
        spot = self.spot_at(event.position())
        if spot:
            self.picked_last = spot
            self.picked.emit(*spot)
        else:
            self._move_to(event.position().x())

    def mouseMoveEvent(self, event) -> None:
        if event.buttons() & Qt.MouseButton.LeftButton:
            self._move_to(event.position().x())
        else:
            self.setCursor(Qt.CursorShape.PointingHandCursor)

    def keyPressEvent(self, event) -> None:
        if event.key() == Qt.Key.Key_Space:
            self.play_pressed.emit()
            return
        step = {Qt.Key.Key_Left: -1, Qt.Key.Key_Right: 1}.get(event.key())
        if step is None:
            super().keyPressEvent(event)
        else:
            self._move(self.now + step)

    def _move_to(self, x: float) -> None:
        width = max(self.width() - 2 * MARGIN, 1)
        self._move((x - MARGIN) / width * self.duration)

    def _move(self, seconds: float) -> None:
        self.go_to(min(max(seconds, 0.0), self.duration))
        self.moved.emit(self.now)

    def event(self, event) -> bool:
        if event.type() == QEvent.Type.ToolTip:
            marker = self.marker_at(QPointF(event.pos()))
            QToolTip.showText(event.globalPos(), self.words(marker) if marker else "", self)
            return True
        return super().event(event)

    def words(self, marker: Marker) -> str:
        """What the marker stands for, when the mouse rests on it."""
        lines = [f"{self.cards[number].title} at {clock(seconds)}"
                 for number, seconds in marker.spots[:SHOW]]
        if len(marker.spots) > SHOW:
            lines.append(f"and {len(marker.spots) - SHOW} more")
        if len(marker.spots) > 1:
            lines.append("Click again for the next one")
        return "\n".join(lines)

    # Drawing it

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        small = self.font()
        small.setPixelSize(12)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setPen(Qt.PenStyle.NoPen)
        for marker in self.markers():
            if any(number == self.open for number, _ in marker.spots):
                painter.setPen(Qt.PenStyle.NoPen)
                painter.setBrush(QColor(RAISED))
                painter.drawRoundedRect(marker.area, 6, 6)
            paint_tone(painter, marker.level,
                       QRectF(marker.x - ICON / 2, 14 - ICON / 2, ICON, ICON))
            if len(marker.spots) > 1:
                painter.setPen(QColor(INK))
                painter.setFont(small)
                painter.drawText(QRectF(marker.x + ICON / 2 + 1, 0, NUMBER + 4, 28),
                                 Qt.AlignmentFlag.AlignVCenter, str(len(marker.spots)))
        painter.setPen(Qt.PenStyle.NoPen)
        self._paint_wave(painter)

        y = MARKERS + WAVE + TRACK / 2
        painter.setPen(QPen(QColor(EDGE), 4, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        painter.drawLine(QPointF(MARGIN, y), QPointF(self.width() - MARGIN, y))
        x = self.x(self.now)
        painter.setPen(QPen(QColor(INK), 2))
        painter.drawLine(QPointF(x, MARKERS), QPointF(x, y))
        painter.setBrush(QColor(INK))
        painter.drawEllipse(QPointF(x, y), 7, 7)
        if self.hasFocus():
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.drawEllipse(QPointF(x, y), 11, 11)
        painter.end()

    def _paint_wave(self, painter: QPainter) -> None:
        """The left side goes up from the middle, and the right side goes down."""
        painter.setBrush(QColor(NIGHT))
        painter.drawRoundedRect(QRectF(0, MARKERS, self.width(), WAVE), 4, 4)
        if self.wave is None:
            return
        middle = MARKERS + WAVE / 2
        tallest = WAVE / 2 - 4
        space = (self.width() - 2 * MARGIN) / len(self.wave.left)
        painter.setPen(QPen(QColor(EDGE), max(space * 0.6, 1)))
        for number, (left, right) in enumerate(zip(self.wave.left, self.wave.right)):
            x = MARGIN + (number + 0.5) * space
            # The square root is closer to how loud things seem to us.
            for loud, way in ((left, -1), (right, 1)):
                height = max(loud ** 0.5 * tallest, 0.5)
                painter.drawLine(QPointF(x, middle + way),
                                 QPointF(x, middle + way * (1 + height)))
