"""Draws the app's icon and the small icons inside it, so there are no picture
files to keep track of.
"""

import struct
from functools import cache

from PySide6.QtCore import QBuffer, QByteArray, QRectF, Qt
from PySide6.QtGui import QIcon, QPainter, QPixmap
from PySide6.QtSvg import QSvgRenderer

from video_qc.ui.style import INK, LOGO_DEEP, LOGO_LIGHT, ON_ACCENT, TONES

# Windows asks for the in-between sizes on screens set to 125% or 150%. Without them
# it shrinks a bigger one, which looks blurry.
SIZES = (16, 20, 24, 30, 32, 36, 40, 48, 64, 128, 256)
TINY = 24  # up to this size, the app's icon is drawn bolder


def _logo(triangle: str, check: str, thickness: float) -> str:
    """A play button with a check mark in it: a video that has been checked."""
    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24"><defs>
<linearGradient id="fade" x1="0" y1="0" x2="1" y2="1">
<stop offset="0" stop-color="{LOGO_LIGHT}"/><stop offset="1" stop-color="{LOGO_DEEP}"/>
</linearGradient></defs>
<rect width="24" height="24" rx="5.5" fill="url(#fade)"/>
<path d="{triangle}" fill="{ON_ACCENT}" stroke="{ON_ACCENT}" stroke-width="2.4"
stroke-linejoin="round"/>
<path d="{check}" fill="none" stroke="{INK}" stroke-width="{thickness}"
stroke-linecap="round" stroke-linejoin="round"/></svg>"""


LOGO = _logo("M7.5 5.2v13.6L19 12z", "M9 12.1l2.2 2.2 3.9-4.2", 1.9)
TINY_LOGO = _logo("M5.7 4v16L20.3 12z", "M7.6 12.2l2.6 2.6 4.6-5", 2.5)

# Each has its own shape, so nobody has to tell the colors apart.
SHAPES = {
    "fix": "M8 2h8l6 6v8l-6 6H8l-6-6V8zM12 7v6M12 16.8v.2",
    "check": "M12 3L2 20h20zM12 10v4M12 17v.2",
    "note": "M12 2a10 10 0 1 0 0 20 10 10 0 0 0 0-20zM12 11v5M12 7.5v.2",
    "ok": "M12 2a10 10 0 1 0 0 20 10 10 0 0 0 0-20zM7.5 12.5l3 3 6-6.5",
}


# Drawn in one plain color, for buttons.
SIGNS = {
    "play": "M7 4.5v15l12-7.5z",
    "pause": "M8 5v14M16 5v14",
    "closed": "M9 6l6 6-6 6",
    "open": "M6 9l6 6 6-6",
}


def draw_icon(size: int) -> QPixmap:
    """The app's own icon."""
    return _picture(TINY_LOGO if size <= TINY else LOGO, size)


def app_icon() -> QIcon:
    icon = QIcon()
    for size in SIZES:
        icon.addPixmap(draw_icon(size))
    return icon


def windows_icon() -> bytes:
    """An .ico file with every size in it. Qt can only save one size."""
    pictures = []
    for size in SIZES:
        buffer = QBuffer()
        buffer.open(QBuffer.OpenModeFlag.WriteOnly)
        draw_icon(size).save(buffer, "PNG")
        pictures.append(buffer.data().data())
    header = struct.pack("<3H", 0, 1, len(SIZES))
    start = len(header) + 16 * len(SIZES)
    for size, picture in zip(SIZES, pictures):
        side = size % 256  # the format writes 256 as 0
        header += struct.pack("<4B2H2I", side, side, 0, 0, 1, 32, len(picture), start)
        start += len(picture)
    return header + b"".join(pictures)


@cache
def sign(name: str) -> QIcon:
    """A small icon for a button."""
    icon = QIcon()
    for size in SIZES:
        icon.addPixmap(_picture(_outline(SIGNS[name], INK), size))
    return icon


def paint_tone(painter: QPainter, tone: str, place: QRectF) -> None:
    """Draw the icon for a problem, a note or a success.

    It is drawn as shapes, straight to the screen. A ready-made picture would look
    blocky on screens that make everything 125% or 150% larger.
    """
    _renderer(_outline(SHAPES[tone], TONES[tone])).render(painter, place)


def paint_logo(painter: QPainter, place: QRectF) -> None:
    _renderer(LOGO).render(painter, place)


def _outline(shape: str, color: str) -> str:
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24"><path '
            f'd="{shape}" fill="none" stroke="{color}" stroke-width="2" '
            'stroke-linecap="round" stroke-linejoin="round"/></svg>')


@cache
def _renderer(drawing: str) -> QSvgRenderer:
    return QSvgRenderer(QByteArray(drawing.encode()))


def _picture(drawing: str, size: int) -> QPixmap:
    picture = QPixmap(size, size)
    picture.fill(Qt.GlobalColor.transparent)
    painter = QPainter(picture)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    _renderer(drawing).render(painter, QRectF(0, 0, size, size))
    painter.end()
    return picture
