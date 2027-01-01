"""Tests for checking many videos at once."""

import hashlib
import sys
from pathlib import Path

import pytest
from PySide6.QtCore import QEventLoop, QMimeData, QPointF, Qt, QTimer, QUrl
from PySide6.QtGui import QDesktopServices, QDropEvent
from PySide6.QtWidgets import QApplication, QFileDialog

from test_window import make_clip, wait_for_result, window, words_on  # noqa: F401 (window is a fixture)
from video_qc import batch
from video_qc.batch import check_one, find_videos
from video_qc.core.assignment import Assignment
from video_qc.core.specs import ExpectedSpecs
from video_qc.media.ffmpeg import Cancelled
from video_qc.scan import Report
from video_qc.ui import wording
from video_qc.ui.unsaved import ask_about_list


def wait_for_list(window):
    loop = QEventLoop()
    window.check_finished.connect(loop.quit)
    QTimer.singleShot(30_000, loop.quit)
    loop.exec()
    assert window.many is None, "the checks never finished"


def rows(window):
    return {row.name: (row.status.text(), row.level) for row in window.batch.rows}


@pytest.fixture
def class_folder(tmp_path):
    folder = tmp_path / "Period 3"
    (folder / "Zoe").mkdir(parents=True)
    make_clip(folder / "ben.mp4")
    make_clip(folder / "Ana.mp4", "eq(n,45)")
    make_clip(folder / "Zoe" / "film.mov", sound="")
    (folder / "broken.mp4").write_text("This is not a video")
    (folder / "notes.txt").write_text("Not a video, and not called one")
    return folder


def test_finds_videos_in_folders_in_name_order(class_folder):
    (class_folder / "._ben.mp4").write_text("A hidden file that a Mac made")
    (class_folder / ".trash").mkdir()
    (class_folder / ".trash" / "old.mp4").write_text("")
    names = [name for _, name in find_videos([class_folder])]
    assert names == ["Ana.mp4", "ben.mp4", "broken.mp4", "Zoe/film.mov"]


def test_files_chosen_by_hand_are_kept_and_never_listed_twice(class_folder):
    ana = class_folder / "Ana.mp4"
    odd = class_folder / "notes.txt"
    names = [name for _, name in find_videos([ana, class_folder, ana, odd])]
    assert names.count("Ana.mp4") == 1
    assert "notes.txt" in names


@pytest.mark.skipif(sys.platform == "win32", reason="Windows locks folders another way")
def test_a_folder_that_cannot_be_opened_is_listed_with_the_reason(class_folder):
    # Left out, it would look the same as a student with no problems.
    locked = class_folder / "Zoe"
    locked.chmod(0)
    try:
        videos = find_videos([class_folder])
        reason = check_one(locked)
    finally:
        locked.chmod(0o755)
    assert [name for _, name in videos] == ["Ana.mp4", "ben.mp4", "broken.mp4", "Zoe"]
    assert "folder could not be opened" in reason


def test_looking_for_videos_can_be_stopped(class_folder):
    with pytest.raises(Cancelled):
        find_videos([class_folder], lambda: True)


def unknown(folder):
    others = []
    find_videos([folder], on_other=lambda path: others.append(path.name))
    return sorted(others)


def test_files_that_could_be_videos_are_counted(class_folder):
    for name in ("tape.m2t", "old.QT", "web.divx", "no ending", "half.mp4.part"):
        (class_folder / name).write_text("")
    assert unknown(class_folder) == ["half.mp4.part", "no ending", "old.QT", "tape.m2t",
                                     "web.divx"]


def test_ordinary_and_hidden_files_are_not_counted(class_folder):
    for name in (".DS_Store", "._tape.m2t", "Thumbs.db", "desktop.ini", "Script.DOCX",
                 "photo.JPG", "song.mp3", "film.prproj", "rules.videoqc", "class.zip"):
        (class_folder / name).write_text("")
    for hidden in (".cache", "Ana.imovielibrary"):
        (class_folder / hidden).mkdir()
        (class_folder / hidden / "CurrentVersion.flexolibrary").write_text("")
    assert unknown(class_folder) == []


@pytest.mark.parametrize("ending", [
    ".mpg", ".mpeg", ".m2ts", ".ts", ".3gp", ".flv", ".ogv", ".vob", ".MPG"])
def test_older_and_camera_kinds_of_video_are_found_too(tmp_path, ending):
    # A video that is left out looks the same as a video with no problems.
    (tmp_path / f"film{ending}").write_text("")
    assert [name for _, name in find_videos([tmp_path])] == [f"film{ending}"]


def test_two_folders_at_once_keep_their_videos_apart(tmp_path):
    for period in ("Period 1", "Period 2"):
        (tmp_path / period).mkdir()
        (tmp_path / period / "ana.mp4").write_text("")
    names = [name for _, name in find_videos(
        [tmp_path / "Period 1", tmp_path / "Period 2"])]
    assert names == ["Period 1/ana.mp4", "Period 2/ana.mp4"]


def test_an_unexpected_error_does_not_stop_the_rest(monkeypatch, tmp_path, capsys):
    def fail(*args):
        raise RuntimeError("surprise")
    monkeypatch.setattr(batch, "check_video", fail)
    reason = check_one(tmp_path / "a.mp4")
    # A student gets plain words. The details are for whoever runs it from a terminal.
    assert reason == batch.UNEXPECTED
    assert "surprise" not in reason
    assert "surprise" in capsys.readouterr().err


def test_a_result_that_can_not_be_shown_does_not_stay_on_checking(
        window, tmp_path, monkeypatch):  # noqa: F811
    real = wording.batch_result

    def fail_once(result):
        if isinstance(result, Report):
            raise RuntimeError("surprise")
        return real(result)
    monkeypatch.setattr(wording, "batch_result", fail_once)
    make_clip(tmp_path / "a.mp4")
    window.check_many([str(tmp_path)])
    wait_for_list(window)
    assert rows(window) == {"a.mp4": (real(batch.UNEXPECTED)[0], "fix")}
    assert not window.batch.rows[0].isEnabled()  # there is nothing to open


def test_checks_a_folder_and_says_which_videos_need_a_look(
        window, class_folder, monkeypatch):  # noqa: F811
    monkeypatch.setattr(QFileDialog, "getExistingDirectory",
                        lambda *args: str(class_folder))
    window.start.folder.click()
    assert window.pages.currentWidget() is window.batch
    wait_for_list(window)
    found = rows(window)
    assert found["Ana.mp4"] == ("1 to fix", "fix")
    assert found["ben.mp4"] == ("No problems found", "ok")
    assert found["Zoe/film.mov"] == ("1 to check", "check")
    assert found["broken.mp4"][1] == "fix"
    assert "not a video file" in found["broken.mp4"][0]
    assert window.batch.title.text() == "3 of 4 videos need a look"
    assert window.batch.words.text() == (
        "1 with something to fix, 1 with something to check and 1 that couldn't be "
        "checked. Pick a video to see more.")
    assert not window.batch.rows[2].isEnabled()  # nothing to open


def test_opening_a_video_and_going_back(window, class_folder):  # noqa: F811
    window.check_many([str(class_folder)])
    wait_for_list(window)
    window.batch.rows[0].click()
    assert window.pages.currentWidget() is window.review
    assert "Black flash" in words_on(window.review)
    assert window.review.main.text() == "Back to the list"
    window.review.main.click()
    assert window.pages.currentWidget() is window.batch
    assert window.batch.opened is window.batch.rows[0]
    window.bar.start_over.click()
    assert not window.start.last.isHidden()
    window.start.last.click()
    assert window.pages.currentWidget() is window.batch


def test_filter_hides_videos_without_problems(window, class_folder):  # noqa: F811
    window.check_many([str(class_folder)])
    wait_for_list(window)
    assert window.batch.needed.text() == "Needs a look (3)"
    window.batch.needed.click()
    assert [row.name for row in window.batch.rows if row.isHidden()] == ["ben.mp4"]
    window.batch.all.click()
    assert not any(row.isHidden() for row in window.batch.rows)


def test_stopping_keeps_what_is_done(window, tmp_path):  # noqa: F811
    make_clip(tmp_path / "a.mp4")
    for name in "bc":
        make_clip(tmp_path / f"{name}.mp4", seconds=20, size="1280x720")
    window.check_many([str(tmp_path)])
    window.many.checked.connect(lambda *args: window.batch.stop.click())
    wait_for_list(window)
    assert window.pages.currentWidget() is window.batch
    assert window.batch.title.text() == "Stopped after 1 of 3 videos"
    assert rows(window)["a.mp4"][0] == "No problems found"
    assert rows(window)["c.mp4"][0] == "Not checked"


def test_stopping_before_anything_is_done_goes_to_the_start(
        window, tmp_path):  # noqa: F811
    make_clip(tmp_path / "a.mp4", seconds=20, size="1280x720")
    window.check_many([str(tmp_path)])
    window.batch.stop.click()
    wait_for_list(window)
    assert window.pages.currentWidget() is window.start


def test_a_folder_without_videos_explains_it(window, tmp_path):  # noqa: F811
    window.check_many([str(tmp_path)])
    wait_for_list(window)
    assert window.pages.currentWidget() is window.error
    assert window.error.title.text() == "There are no videos there"


def test_a_folder_without_videos_does_not_wipe_the_last_list(
        window, class_folder, tmp_path):  # noqa: F811
    window.check_many([str(class_folder)])
    wait_for_list(window)
    before, title = rows(window), window.batch.title.text()
    empty = tmp_path / "Empty"
    empty.mkdir()
    window.check_many([str(empty)])
    wait_for_list(window)
    assert window.pages.currentWidget() is window.error
    window.go_to_start()
    window.start.last.click()
    assert window.pages.currentWidget() is window.batch
    assert (rows(window), window.batch.title.text()) == (before, title)
    assert not window.batch.save.isHidden()
    assert window.batch.stop.isHidden()
    assert window._report_title() == "Video check: Period 3"


def other_folder(tmp_path):
    folder = tmp_path / "Period 4"
    folder.mkdir()
    make_clip(folder / "a.mp4")
    return str(folder)


def test_asks_before_a_new_folder_replaces_a_list_that_was_not_saved(
        window, class_folder, tmp_path):  # noqa: F811
    window.check_many([str(class_folder)])
    wait_for_list(window)
    asked = []
    window.ask_about_list = lambda: asked.append(True) or "cancel"
    window.check_many([other_folder(tmp_path)])
    assert asked == [True]
    assert window.many is None  # nothing was started
    assert len(rows(window)) == 4
    window.ask_about_list = lambda: "discard"
    window.check_many([str(tmp_path / "Period 4")])
    wait_for_list(window)
    assert list(rows(window)) == ["a.mp4"]


@pytest.mark.parametrize("words, answer", [
    ("Save report", "save"), ("Don't save", "discard"), ("Go back", "cancel")])
def test_the_question_about_a_list_has_three_answers(window, words, answer):  # noqa: F811
    def press():
        box = QApplication.activeModalWidget()
        next(b for b in box.buttons() if b.text() == words).click()
    QTimer.singleShot(0, press)
    assert ask_about_list(window) == answer


def test_closing_the_question_is_the_same_as_going_back(window):  # noqa: F811
    QTimer.singleShot(0, lambda: QApplication.activeModalWidget().reject())
    assert ask_about_list(window) == "cancel"


def never_ask():
    pytest.fail("asked about a list when there was nothing to lose")


def test_a_saved_list_is_replaced_without_asking(
        window, class_folder, tmp_path):  # noqa: F811
    window.check_many([str(class_folder)])
    wait_for_list(window)
    assert window.write_report(tmp_path / "report.html")
    window.ask_about_list = never_ask
    window.check_many([other_folder(tmp_path)])
    wait_for_list(window)
    assert list(rows(window)) == ["a.mp4"]
    window.ask_about_list = lambda: "discard"  # the new list isn't saved yet


def test_dismissing_something_after_saving_makes_the_report_out_of_date(
        window, tmp_path):  # noqa: F811
    make_clip(tmp_path / "a.mp4", "eq(n,45)")
    window.check_many([str(tmp_path)])
    wait_for_list(window)
    assert window.write_report(tmp_path / "report.html")
    assert window.batch.saved
    window.batch.rows[0].click()
    window.review.issues[0].turn.click()
    assert not window.batch.saved


def test_closing_asks_about_a_list_that_was_not_saved(
        window, tmp_path, monkeypatch):  # noqa: F811
    make_clip(tmp_path / "a.mp4")
    window.check_many([str(tmp_path)])
    wait_for_list(window)
    window.ask_about_list = lambda: "cancel"
    assert not window.close()  # it stays open, with the list
    assert len(rows(window)) == 1
    # Saving, then changing your mind in the save window, also keeps it open.
    window.ask_about_list = lambda: "save"
    monkeypatch.setattr(QFileDialog, "getSaveFileName", lambda *args: ("", ""))
    assert not window.close()
    saved = tmp_path / "report.html"
    monkeypatch.setattr(QFileDialog, "getSaveFileName", lambda *args: (str(saved), ""))
    monkeypatch.setattr(QDesktopServices, "openUrl", lambda url: True)
    assert window.close()
    assert "a.mp4" in saved.read_text(encoding="utf-8")


def test_closing_does_not_ask_when_there_is_no_list_to_lose(
        window, tmp_path):  # noqa: F811
    window.ask_about_list = never_ask
    window.check(make_clip(tmp_path / "a.mp4", "eq(n,45)"))
    wait_for_result(window)
    assert window.close()


def test_finishing_does_not_pull_someone_away_from_a_video(
        window, tmp_path):  # noqa: F811
    make_clip(tmp_path / "a.mp4", "eq(n,45)")
    make_clip(tmp_path / "b.mp4", seconds=4, size="1280x720")
    window.check_many([str(tmp_path)])
    window.many.checked.connect(
        lambda number, result: number == 0 and window.batch.rows[0].click())
    wait_for_list(window)
    assert window.pages.currentWidget() is window.review
    window.review.main.click()
    assert window.batch.title.text() == "1 of 2 videos needs a look"


def test_only_one_check_runs_at_a_time(window, tmp_path):  # noqa: F811
    clip = make_clip(tmp_path / "a.mp4")
    window.check_many([str(tmp_path)])
    window.check(clip)
    assert window.worker is None
    assert not window._can_drop()
    wait_for_list(window)


def test_closing_the_window_stops_everything(window, tmp_path):  # noqa: F811
    make_clip(tmp_path / "a.mp4", seconds=20, size="1280x720")
    window.check_many([str(tmp_path)])
    window.close()
    assert window.many is None or window.many.isFinished()


def test_dropping_several_files_with_an_assignment(window, tmp_path):  # noqa: F811
    window.assignment = None
    clips = [make_clip(tmp_path / f"{name}.mp4") for name in "ab"]
    data = QMimeData()
    data.setUrls([QUrl.fromLocalFile(clip) for clip in clips])
    window.use_assignment(Assignment("Short film", ExpectedSpecs(longest=1)))
    window.dropEvent(QDropEvent(
        QPointF(10, 10), Qt.DropAction.CopyAction, data,
        Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier))
    wait_for_list(window)
    assert set(rows(window).values()) == {("1 to fix", "fix")}  # both too long


def test_a_long_list_fits_the_smallest_window(window, tmp_path):  # noqa: F811
    window.batch.begin()
    window.batch.show_videos(
        [(tmp_path / str(n), f"{'very_long_name_' * 12}{n}.mp4") for n in range(60)])
    for number in range(60):
        window.batch.show_result(number, "It broke.")
    window.batch.end()
    window.show_page(window.batch)
    window.setAttribute(Qt.WidgetAttribute.WA_DontShowOnScreen)
    window.show()
    window.resize(window.minimumSize())
    QApplication.processEvents()
    # A long name must not push the list sideways, which would cut off the icons.
    assert window.batch.scroll.widget().width() <= window.batch.scroll.viewport().width()
    assert window.minimumSizeHint().width() <= window.minimumWidth()
    assert window.minimumSizeHint().height() <= window.minimumHeight()


@pytest.mark.parametrize("counts, title", [
    ((30, 30, 0, 0, 0), "No problems found in 30 videos"),
    ((30, 30, 1, 0, 0), "1 of 30 videos needs a look"),
    ((30, 12, 3, 2, 1), "Stopped after 12 of 30 videos"),
])
def test_headlines(counts, title):
    assert wording.batch_headline(*counts)[0] == title


def test_checking_never_changes_the_video_or_leaves_files_next_to_it(tmp_path):
    video = Path(make_clip(tmp_path / "film.mp4", "eq(n,45)"))
    before = (hashlib.sha256(video.read_bytes()).hexdigest(), video.stat().st_mtime_ns)
    assert isinstance(check_one(video), Report)
    assert (hashlib.sha256(video.read_bytes()).hexdigest(),
            video.stat().st_mtime_ns) == before
    assert [file.name for file in tmp_path.iterdir()] == ["film.mp4"]


def test_result_is_a_report_or_a_reason(tmp_path):
    assert isinstance(check_one(make_clip(tmp_path / "a.mp4")), Report)
    assert isinstance(check_one(tmp_path / "gone.mp4"), str)


def test_dismissing_a_problem_changes_the_list(window, tmp_path):
    make_clip(tmp_path / "a.mp4", "eq(n,45)")
    make_clip(tmp_path / "b.mp4")
    window.check_many([str(tmp_path)])
    wait_for_list(window)
    assert window.batch.title.text() == "1 of 2 videos needs a look"
    window.batch.rows[0].click()
    window.review.issues[0].turn.click()
    window.review.main.click()
    assert window.batch.title.text() == "No problems found in 2 videos"
    assert window.batch.rows[0].status.text() == "Nothing left to look at. 1 dismissed"


def test_a_list_can_still_be_opened_after_checking_one_video(
        window, class_folder):  # noqa: F811
    window.check_many([str(class_folder)])
    wait_for_list(window)
    window.go_to_start()
    assert window.start.last_list.isHidden()  # the last check is the list
    window.open_file(str(class_folder / "ben.mp4"))
    wait_for_result(window)
    window.go_to_start()
    window.start.last_list.click()
    assert window.pages.currentWidget() is window.batch
    assert len(rows(window)) == 4


def test_the_list_and_the_report_say_how_many_files_were_not_checked(
        window, tmp_path):  # noqa: F811
    folder = tmp_path / "Period 3"
    folder.mkdir()
    make_clip(folder / "a.mp4")
    for name in ("tape.m2t", "no ending", "notes.txt"):
        (folder / name).write_text("")
    window.check_many([str(folder), str(folder)])  # twice, but counted once
    assert window.batch.others.isHidden()  # not known yet
    wait_for_list(window)
    assert window.batch.title.text() == "No problems found in 1 video"
    assert not window.batch.others.isHidden()
    assert window.batch.others.text() == (
        "2 other files were not checked. If one is a video, drop it on the window by itself.")
    assert window.write_report(tmp_path / "report.html")
    page = (tmp_path / "report.html").read_text(encoding="utf-8")
    assert "2 other files were not checked, because Video QC didn&#x27;t recognize them." in page


def test_nothing_is_said_when_every_file_was_checked_or_is_ordinary(
        window, class_folder, tmp_path):  # noqa: F811
    window.check_many([str(class_folder)])
    wait_for_list(window)
    assert window.batch.others.isHidden()
    window.write_report(tmp_path / "report.html")
    assert "other file" not in (tmp_path / "report.html").read_text(encoding="utf-8")


def test_a_folder_with_only_unknown_files_says_so(window, tmp_path):  # noqa: F811
    (tmp_path / "tape.m2t").write_text("")
    window.check_many([str(tmp_path)])
    wait_for_list(window)
    assert window.error.title.text() == "There are no videos there"
    assert "1 other file was not checked. If it is a video, drop it" in (
        window.error.words.text())
