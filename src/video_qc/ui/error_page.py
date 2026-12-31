"""Shown when a file can't be checked. There is always a way on from here."""

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QHBoxLayout, QVBoxLayout, QWidget

from video_qc.ui.widgets import button, text, tone_mark


class ErrorPage(QWidget):
    def __init__(self, choose, go_back):
        super().__init__()
        self.setObjectName("page")
        self.title = text(name="title")
        self.words = text(name="soft")
        self.words.setMaximumWidth(560)
        self.again = button("Choose another video", choose, main=True)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 12, 20, 20)
        layout.setSpacing(12)
        layout.addStretch()
        layout.addWidget(tone_mark("fix", 28), alignment=Qt.AlignmentFlag.AlignCenter)
        for label in (self.title, self.words):
            label.setAlignment(Qt.AlignmentFlag.AlignCenter)
            row = QHBoxLayout()
            row.addWidget(label)
            layout.addLayout(row)
        layout.addSpacing(6)
        buttons = QHBoxLayout()
        buttons.addStretch()
        buttons.addWidget(self.again)
        buttons.addWidget(button("Back to start", go_back))
        buttons.addStretch()
        layout.addLayout(buttons)
        layout.addStretch()

    def show_error(self, message: str,
                   title: str = "This video couldn't be checked") -> None:
        self.title.setText(title)
        self.words.setText(message)
