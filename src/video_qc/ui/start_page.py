"""The first screen. Its only job is to get a video chosen."""

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QFrame, QHBoxLayout, QVBoxLayout, QWidget

from video_qc.ui.widgets import button, text
from video_qc.ui.wording import WHAT_IT_DOES


class StartPage(QWidget):
    def __init__(self, choose, choose_folder, open_last, open_list):
        super().__init__()
        self.setObjectName("page")
        self.note = text(name="soft")
        self.drop = QFrame()
        self.drop.setObjectName("drop")
        self.choose = button("Choose a video", choose, main=True)
        self.choose.setMinimumSize(190, 50)
        self.folder = button("Check a whole folder", choose_folder)
        self.last = button("Open the last check", open_last)
        self.last_list = button("Open the last list", open_list)

        inside = QVBoxLayout(self.drop)
        inside.setContentsMargins(24, 20, 24, 20)
        inside.setSpacing(14)
        inside.addStretch()
        self.title = text(name="huge")
        self.words = text(name="soft")
        for label in (self.title, self.words):
            label.setAlignment(Qt.AlignmentFlag.AlignCenter)
            inside.addWidget(label)
        inside.addSpacing(6)
        inside.addWidget(self.choose, alignment=Qt.AlignmentFlag.AlignCenter)
        inside.addWidget(self.folder, alignment=Qt.AlignmentFlag.AlignCenter)
        formats = text("MP4, MOV, MKV, AVI and most other video files", "softSmall")
        formats.setAlignment(Qt.AlignmentFlag.AlignCenter)
        inside.addWidget(formats)
        inside.addStretch()

        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 4, 20, 16)
        layout.setSpacing(12)
        layout.addWidget(self.note)
        layout.addWidget(self.drop, stretch=1)
        earlier = QHBoxLayout()
        earlier.addWidget(self.last)
        earlier.addWidget(self.last_list)
        earlier.addStretch()
        layout.addLayout(earlier)
        layout.addWidget(text(
            "Your video stays on this computer and is never changed.", "softSmall"))
        self.show_note("")
        self.ask_for()
        self.last.hide()
        self.last_list.hide()

    def ask_for(self, new_version_of: str = "") -> None:
        """Ask for any video, or for a corrected version of one."""
        self.folder.setVisible(not new_version_of)
        if new_version_of:
            self.title.setText("Drop the new version here")
            self.words.setText(
                f"You'll see which problems from {new_version_of} are fixed.")
        else:
            self.title.setText("Drop your finished video here")
            self.words.setText(WHAT_IT_DOES)

    def show_note(self, words: str) -> None:
        self.note.setText(words)
        self.note.setVisible(bool(words))
