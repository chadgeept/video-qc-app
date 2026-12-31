"""Asks before a list of checked videos is lost.

Checking a whole class takes a while, and the app forgets its results on purpose. So
before a list goes, offer once to save it as a report.
"""

from PySide6.QtWidgets import QMessageBox, QWidget


def ask_about_list(window: QWidget) -> str:
    """Return "save", "discard" or "cancel"."""
    box = QMessageBox(window)
    box.setWindowTitle("Video QC")
    box.setText("This list of videos hasn't been saved")
    box.setInformativeText(
        "Video QC forgets its results when you close it or check another folder. "
        "Save the list as a report first?")
    save = box.addButton("Save report", QMessageBox.ButtonRole.AcceptRole)
    discard = box.addButton("Don't save", QMessageBox.ButtonRole.DestructiveRole)
    # The only button of its kind, so the Esc key and the window's X mean this too.
    box.addButton("Go back", QMessageBox.ButtonRole.RejectRole)
    box.setDefaultButton(save)
    box.exec()
    clicked = box.clickedButton()
    return "save" if clicked is save else "discard" if clicked is discard else "cancel"
