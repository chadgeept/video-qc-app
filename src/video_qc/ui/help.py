"""A short explanation, for anyone who gets stuck."""

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QDialog, QFrame, QHBoxLayout, QScrollArea, QVBoxLayout, QWidget,
)

from video_qc import __version__
from video_qc.ui.widgets import button, text

ANSWERS = [
    ("How do I check a video?",
     "Export it from your editor, then drop the file on the window. Checking starts "
     "by itself."),
    ("How do I see a problem?",
     "Pick it from the list, then press Play. It starts two seconds early, so you "
     "notice the problem begin. You can also drag along the timeline."),
    ("Can I check a whole class at once?",
     "Yes. Choose \"Check a whole folder\", or drop the folder on the window. You get "
     "a list that shows which videos need a look, and can save it as a report to "
     "print or share."),
    ("What does it look for?",
     "Black flashes and black screens, black bars that look like a mistake, and sound "
     "that is missing, stronger on one side, much louder or quieter than the rest, or that "
     "goes on after the picture ends."),
    ("What if a problem is there on purpose?",
     "Open it and choose \"Dismiss, it's fine\". It stops counting, and moves to the end "
     "of the list in case you change your mind. The app forgets it when you close it or "
     "check a new version."),
    ("What can't it see?",
     "Much more, such as blurry shots, a picture that freezes, or music that drowns out "
     "voices. Always watch your video once more yourself."),
    ("What is an assignment?",
     "A small file from your teacher that says how long your video should be, and "
     "things like that. On the first page, choose \"Add an assignment\" to open it "
     "before you check your video. Teachers can make one there too."),
    ("Is my video uploaded?",
     "No. It stays on this computer and is never changed. Results are forgotten when "
     "you close the app, unless you save a report."),
]


class HelpWindow(QDialog):
    def __init__(self, parent: QWidget):
        super().__init__(parent)
        self.setWindowTitle("Help")
        self.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        page = QWidget()
        page.setObjectName("page")
        layout = QVBoxLayout(page)
        layout.setContentsMargins(24, 20, 24, 10)
        layout.setSpacing(4)
        for question, answer in ANSWERS:
            layout.addWidget(text(question, "strong"))
            layout.addWidget(text(answer, "soft"))
            layout.addSpacing(10)
        scroll = QScrollArea()  # for small screens
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        scroll.setWidget(page)
        close = button("Close", self.close, main=True)
        # Always in view, so that a teacher can tell a class which version to use.
        version = text(f"Video QC {__version__}", "softSmall")
        version.setWordWrap(False)
        bottom = QHBoxLayout()
        bottom.setContentsMargins(24, 0, 0, 0)
        bottom.addWidget(version)
        bottom.addStretch()
        bottom.addWidget(close)
        outside = QVBoxLayout(self)
        outside.addWidget(scroll)
        outside.addLayout(bottom)
        outside.setContentsMargins(0, 0, 20, 16)
        self.setFixedWidth(540)
        room = self.screen().availableSize().height() - 80
        self.resize(540, min(layout.heightForWidth(520) + 70, room))
        close.setFocus()
