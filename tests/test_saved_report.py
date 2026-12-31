"""Tests for the report that a teacher can keep or print."""

from datetime import date
from html.parser import HTMLParser

from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import QFileDialog

from test_batch import wait_for_list
from test_window import INFO, loud, make_clip, window  # noqa: F401 (window is a fixture)
from video_qc import __version__
from video_qc.batch import check_one
from video_qc.core.assignment import Assignment
from video_qc.core.specs import ExpectedSpecs
from video_qc.scan import Report
from video_qc.ui.saved_report import make_page

DAY = date(2026, 12, 6)


class Reader(HTMLParser):
    """Reads a page the way a browser does."""

    def __init__(self, page):
        super().__init__()
        self.tags, self.links, self.words = set(), [], []
        self.feed(page)

    def handle_starttag(self, tag, attrs):
        self.tags.add(tag)
        self.links += [value for name, value in attrs if name in ("src", "href")]

    def handle_data(self, data):
        self.words.append(data)

    @property
    def text(self):
        return " ".join("".join(self.words).split())


def test_says_what_to_fix_in_each_video(tmp_path):
    bad = check_one(make_clip(tmp_path / "Ana.mp4", "eq(n,45)"),
                    assignment=Assignment("Short film", ExpectedSpecs(longest=60)))
    page = Reader(make_page("Video check: Period 3", [
        ("Ana.mp4", bad), ("Ben.mp4", "It may be damaged."), ("Cy.mp4", None)], DAY))
    for words in ("Video check: Period 3", "Checked on December 6, 2026",
                  "Assignment: Short film", "Stopped after 2 of 3 videos",
                  "0:01 Black flash", "close the gap", "It may be damaged.",
                  "Not checked"):
        assert words in page.text
    assert "Pick a video" not in page.text  # that only makes sense in the app
    # Two reports can disagree because two versions made them.
    assert f"Made with Video QC {__version__}" in page.text


def test_lists_every_time_a_problem_repeats():
    page = Reader(make_page("Check", [("a.mp4", Report(INFO, loud(5.0, 20.0, 40.0)))], DAY))
    assert "1 to check" in page.text
    assert "It happens at 0:05, 0:20, 0:40." in page.text


def test_dismissed_problems_are_listed_but_do_not_count():
    report = Report(INFO, loud(5.0, 20.0))
    page = Reader(make_page("Check", [("a.mp4", report.dismiss(report.findings))], DAY))
    assert "No problems found in 1 video" in page.text
    assert "Nothing left to look at. 2 dismissed" in page.text
    assert "Dismissed by the person who checked: Much louder than the rest (0:05)" in page.text


def test_names_are_shown_as_words_and_nothing_is_loaded(tmp_path):
    # A Mac allows this file name. A browser must not run it.
    name = "<script>alert(1)</script> & <img src=x>.mp4"
    page = Reader(make_page(name, [(name, name)], DAY))
    assert not page.tags & {"script", "img", "link"}
    assert page.links == []
    assert name in page.text


def test_saving_from_the_list(window, tmp_path, monkeypatch):  # noqa: F811
    folder = tmp_path / "Period 3"
    folder.mkdir()
    make_clip(folder / "Zoë.mp4")
    saved, offered, opened = tmp_path / "report.html", [], []
    monkeypatch.setattr(QFileDialog, "getSaveFileName", lambda *args: (
        offered.append(args[2]), (str(saved), ""))[1])
    monkeypatch.setattr(QDesktopServices, "openUrl",
                        lambda url: opened.append(url.toLocalFile()))
    window.check_many([str(folder)])
    assert window.batch.save.isHidden()  # not until there are results
    wait_for_list(window)
    window.batch.save.click()
    assert "Video check Period 3 20" in offered[0]
    assert "Zoë.mp4" in Reader(saved.read_text(encoding="utf-8")).text
    assert len(opened) == 1
    assert window.batch.words.text() == "Saved as report.html."


def test_nothing_is_saved_without_asking(window, tmp_path, monkeypatch):  # noqa: F811
    make_clip(tmp_path / "a.mp4")
    monkeypatch.setattr(QFileDialog, "getSaveFileName", lambda *args: ("", ""))
    window.check_many([str(tmp_path)])
    wait_for_list(window)
    window.batch.save.click()
    assert [file.name for file in tmp_path.iterdir()] == ["a.mp4"]


def test_a_folder_that_cannot_be_saved_to(window, tmp_path, monkeypatch):  # noqa: F811
    make_clip(tmp_path / "a.mp4")
    gone = tmp_path / "gone" / "report.html"
    monkeypatch.setattr(
        QFileDialog, "getSaveFileName", lambda *args: (str(gone), ""))
    window.check_many([str(tmp_path)])
    wait_for_list(window)
    window.batch.save.click()
    assert "could not be saved" in window.batch.words.text()
