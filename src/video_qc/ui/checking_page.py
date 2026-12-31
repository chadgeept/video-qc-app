"""Shows how a check is going. Everything here comes from the check itself."""

from PySide6.QtCore import QElapsedTimer, QPropertyAnimation, Qt, QTimer
from PySide6.QtGui import QImage
from PySide6.QtWidgets import QHBoxLayout, QProgressBar, QVBoxLayout, QWidget

from video_qc.ui import wording
from video_qc.ui.picture import Picture
from video_qc.ui.widgets import button, text

STEPS = 1000  # enough for the bar to move smoothly


class CheckingPage(QWidget):
    def __init__(self, cancel):
        super().__init__()
        self.setObjectName("page")
        self.picture = Picture()
        self.stage = text(name="title")
        self.percent = text(name="title")
        self.percent.setWordWrap(False)
        self.bar = QProgressBar()
        self.bar.setTextVisible(False)
        self.bar.setFixedHeight(10)
        self.bar.setAccessibleName("Progress")
        self.smooth = QPropertyAnimation(self.bar, b"value", self)
        self.smooth.setDuration(200)
        self.detail = text(name="softSmall")
        self.cancel = button("Cancel", cancel)
        self.clock = QElapsedTimer()
        self.ticker = QTimer(self)
        self.ticker.setInterval(250)
        self.ticker.timeout.connect(self._show_time)
        self.done = ""

        content = QWidget()
        content.setMaximumWidth(860)
        layout = QVBoxLayout(content)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(14)
        top = QHBoxLayout()
        top.addWidget(self.stage, stretch=1)
        top.addWidget(self.percent)
        bottom = QHBoxLayout()
        bottom.addWidget(self.detail, stretch=1)
        bottom.addWidget(self.cancel)
        layout.addWidget(self.picture, stretch=1)
        layout.addLayout(top)
        layout.addWidget(self.bar)
        layout.addLayout(bottom)
        outside = QHBoxLayout(self)
        outside.setContentsMargins(20, 12, 20, 20)
        outside.addWidget(content)

    def begin(self) -> None:
        self.cancel.setText("Cancel")
        self.picture.show_image(QImage())
        self.smooth.stop()
        self.bar.setRange(0, 0)  # moves back and forth until progress arrives
        self.stage.setText("Opening your video")
        self.percent.setText("")
        self.done = ""
        self.clock.start()
        self._show_time()
        self.ticker.start()

    def show_progress(self, fraction: float) -> None:
        self.bar.setRange(0, STEPS)
        self.smooth.stop()
        self.smooth.setStartValue(max(self.bar.value(), 0))
        self.smooth.setEndValue(int(fraction * STEPS))
        self.smooth.start()
        words, self.done = wording.stage(fraction)
        self.stage.setText(words)
        self.percent.setText(f"{int(fraction * 100)}%")
        self._show_time()

    def end(self) -> None:
        self.ticker.stop()
        self.smooth.stop()

    def _show_time(self) -> None:
        seconds = self.clock.elapsed() // 1000
        self.detail.setText(self.done + wording.running_for(seconds))
