"""Draws the cards in different styles, saves them as compressed video, and takes one
frame of each back out. That is how the text would look in a student's export.

    python make_cards.py practice <folder>
"""

import random
import subprocess
import sys
from pathlib import Path

from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QColor, QFont, QGuiApplication, QImage, QPainter

import cards

STYLES = [  # font, height, place, what is behind it
    ("Segoe UI", 90, "middle", "black"), ("Impact", 110, "middle", "busy"),
    ("Arial", 46, "corner", "bar"), ("Georgia", 84, "middle", "busy"),
    ("Segoe Script", 84, "middle", "black"), ("Courier New", 64, "middle", "busy"),
]

LOOKS = {
    "half": "scale=960:-2",
    "smaller": "scale=1280:-2,format=gray",
    "dark": "scale=960:-2,format=gray,negate",
    "bright": "format=gray,lutyuv=y='if(gt(val,205),0,255)',scale=960:-2",
}


def draw(words: str, style: tuple, seed: int) -> QImage:
    font_name, height, place, behind = style
    image = QImage(1920, 1080, QImage.Format.Format_RGB32)
    image.fill(QColor("black"))
    painter = QPainter(image)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    if behind != "black":
        pick = random.Random(seed)
        for _ in range(140):
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QColor.fromHsv(
                pick.randrange(360), 110, pick.randrange(40, 200), 150))
            size = pick.randrange(60, 420)
            painter.drawEllipse(
                pick.randrange(-100, 1900), pick.randrange(-100, 1000), size, size)
    area = QRectF(140, 100, 1640, 880)
    if place == "corner":
        area = QRectF(140, 860, 1300, 90)
        painter.fillRect(area.adjusted(-30, 0, 0, 0), QColor(20, 30, 60, 220))
    font = QFont(font_name)
    font.setPixelSize(height)
    painter.setFont(font)
    side = (Qt.AlignmentFlag.AlignLeft if place == "corner"
            else Qt.AlignmentFlag.AlignHCenter)
    flags = side | Qt.AlignmentFlag.AlignVCenter | Qt.TextFlag.TextWordWrap
    if behind == "busy":  # a soft shadow, as most editors add
        painter.setPen(QColor(0, 0, 0, 190))
        painter.drawText(area.translated(4, 4), flags, words)
    painter.setPen(QColor("white"))
    painter.drawText(area, flags, words)
    painter.end()
    return image


def main() -> None:
    chosen = {"practice": cards.PRACTICE, "test": cards.TEST}[sys.argv[1]]
    folder = Path(sys.argv[2])
    folder.mkdir(parents=True, exist_ok=True)
    app = QGuiApplication([])
    # Mix the styles, so typos and correct cards get the same share of each.
    for number, (words, _) in enumerate(chosen):
        draw(words, STYLES[number % len(STYLES)], number).save(
            str(folder / f"drawn{number:03}.png"))
    del app
    run = ["ffmpeg", "-nostdin", "-v", "error", "-y"]
    subprocess.run([*run, "-framerate", "1", "-i", str(folder / "drawn%03d.png"),
                    "-c:v", "libx264", "-crf", "26", "-pix_fmt", "yuv420p",
                    str(folder / "cards.mp4")], check=True)
    subprocess.run([*run, "-i", str(folder / "cards.mp4"), "-start_number", "0",
                    str(folder / "card%03d-same.png")], check=True)
    # The same frame, changed in ways that a person would still read the same.
    for name, change in LOOKS.items():
        subprocess.run([*run, "-i", str(folder / "cards.mp4"), "-vf", change,
                        "-start_number", "0", str(folder / f"card%03d-{name}.png")],
                       check=True)


if __name__ == "__main__":
    main()
