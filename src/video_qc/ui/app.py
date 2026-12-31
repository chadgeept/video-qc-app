"""Opens the app."""

import sys
from pathlib import Path

from PySide6.QtCore import QEvent, QObject, Qt, QTimer, Signal
from PySide6.QtGui import QFont
from PySide6.QtWidgets import QApplication

from video_qc.ui.icon import app_icon
from video_qc.ui.main_window import MainWindow
from video_qc.ui.self_check import FLAG, SelfCheck
from video_qc.ui.style import STYLE, palette


class FileOpener(QObject):
    """Hears about files that are double-clicked, or dropped on the icon, on a Mac.

    Windows starts the app again with their names. A Mac tells the app that is
    already open instead, one file at a time.
    """

    opened = Signal(list)

    def __init__(self, parent: QObject):
        super().__init__(parent)
        self.waiting: list[str] = []

    def eventFilter(self, watched: QObject, event: QEvent) -> bool:
        if event.type() != QEvent.Type.FileOpen or not event.file():
            return False
        if not self.waiting:
            QTimer.singleShot(0, self._send)  # once the rest have arrived
        self.waiting.append(event.file())
        return True

    def _send(self) -> None:
        paths, self.waiting = self.waiting, []
        self.opened.emit(paths)


def make_app() -> QApplication:
    app = QApplication.instance() or QApplication(sys.argv)
    app.setApplicationName("Video QC")
    app.setStyle("Fusion")  # looks the same on Windows and macOS
    app.styleHints().setColorScheme(Qt.ColorScheme.Dark)  # also the title bar
    app.setPalette(palette())
    app.setWindowIcon(app_icon())
    font = app.font()
    font.setFeature(QFont.Tag("tnum"), 1)  # keeps times from jumping about
    app.setFont(font)
    app.setStyleSheet(STYLE)
    return app


def main() -> int:
    app = make_app()
    window = MainWindow()
    files = sys.argv[1:]
    if files[:1] == [FLAG]:
        if len(files) < 2:  # only a script uses this, but it should still be told
            print(f"Use it like this: Video QC {FLAG} result.txt video.mp4",
                  file=sys.stderr)
            return 2
        SelfCheck(window, Path(files[1]))
        files = files[2:]
    opener = FileOpener(app)
    opener.opened.connect(window.open_if_free)
    app.installEventFilter(opener)
    window.show()
    # On Windows, dropping files on the app's icon passes them in here.
    window.open_files(files)
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
