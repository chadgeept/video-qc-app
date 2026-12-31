"""Shows one frame of a video."""

from PySide6.QtCore import QRectF, QSize, Qt
from PySide6.QtGui import QColor, QImage, QPainter, QPainterPath
from PySide6.QtWidgets import QSizePolicy, QWidget

from video_qc.ui.style import INK, NIGHT


class Picture(QWidget):
    """Shows one frame, as large as it fits."""

    def __init__(self):
        super().__init__()
        self.setMinimumSize(320, 150)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self.setAccessibleName("Picture from your video")
        self.image = QImage()
        self.words = ""

    def sizeHint(self) -> QSize:
        return QSize(800, 450)

    def show_words(self, words: str) -> None:
        self.words = words
        self.update()

    def show_image(self, image: QImage) -> None:
        self.image = image
        self.update()

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        painter.setRenderHints(QPainter.RenderHint.Antialiasing
                               | QPainter.RenderHint.SmoothPixmapTransform)
        whole = QRectF(self.rect())
        shape = QPainterPath()
        shape.addRoundedRect(whole, 6, 6)
        painter.setClipPath(shape)
        painter.fillRect(whole, QColor("black"))
        if not self.image.isNull():
            size = self.image.size().toSizeF().scaled(
                whole.size(), Qt.AspectRatioMode.KeepAspectRatio)
            place = QRectF(whole.topLeft(), size)
            place.moveCenter(whole.center())
            painter.drawImage(place, self.image)
        if self.words:
            space = painter.fontMetrics().boundingRect(self.words).adjusted(-12, -7, 12, 7)
            space.moveCenter(whole.center().toPoint())
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QColor(NIGHT))
            painter.drawRoundedRect(space, 6, 6)
            painter.setPen(QColor(INK))
            painter.drawText(space, Qt.AlignmentFlag.AlignCenter, self.words)
        painter.end()
