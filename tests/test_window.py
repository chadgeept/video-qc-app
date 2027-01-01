"""Tests for the app window and its wording.

The window is never shown on screen, so these can run anywhere.
"""

import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import re
import subprocess
import time
from contextlib import suppress
from fractions import Fraction
from pathlib import Path

import pytest
from PySide6.QtCore import QEventLoop, QMimeData, QPoint, QPointF, Qt, QTimer, QUrl
from PySide6.QtGui import QDropEvent, QImage
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QFileDialog, QLabel, QPushButton

from video_qc import __version__, batch
from video_qc.checks.black import check_black
from video_qc.checks.silence import check_silence
from video_qc.compare import fixed
from video_qc.core.assignment import Assignment
from video_qc.core.findings import Finding, Outcome, Section
from video_qc.core.specs import ExpectedSpecs, Measured, compare_specs
from video_qc.media.black import BlackScan
from video_qc.media.probe import AudioInfo, MediaInfo, read_media_info
from video_qc.media.sound import SoundScan
from video_qc.media.preview import grab_still, read_wave
from video_qc.scan import Report
from video_qc.ui import wording, worker
from video_qc.ui.app import make_app
from video_qc.ui.help import HelpWindow
from video_qc.ui.main_window import MainWindow
from video_qc.ui.timeline import NUMBER

INFO = MediaInfo(Path("clip.mp4"), 1920, 1080, Fraction(30), False, 60.0, "h264",
                 None, ())


@pytest.fixture
def window():
    make_app()
    made = MainWindow()
    made.review.player.volume = 0.0
    made.ask_about_list = lambda: "discard"  # a real question would wait for a click
    yield made
    made.close()


def make_clip(path, black="0", seconds=2, size="320x180", sound="sine"):
    subprocess.run(
        ["ffmpeg", "-v", "error", "-y", "-f", "lavfi",
         "-i", f"testsrc2=s={size}:r=30:d={seconds}",
         *(["-f", "lavfi", "-i", f"{sound},atrim=end={seconds}"] if sound else []),
         "-vf", f"drawbox=c=black:t=fill:enable='{black}'",
         "-c:v", "mpeg4", "-q:v", "4", str(path)], check=True)
    return str(path)


def wait_for_result(window, after_start=lambda: None):
    loop = QEventLoop()
    window.check_finished.connect(loop.quit)
    QTimer.singleShot(0, after_start)
    QTimer.singleShot(30_000, loop.quit)
    loop.exec()
    assert window.worker is None, "the check never finished"


def words_on(page):
    return "\n".join(label.text() for label in page.findChildren(QLabel))


def test_finds_a_gap_and_explains_it(window, tmp_path):
    window.check(make_clip(tmp_path / "My film.mp4", "eq(n,45)"))
    assert window.pages.currentWidget() is window.checking
    wait_for_result(window)
    assert window.pages.currentWidget() is window.review
    words = words_on(window.review)
    assert window.bar.file_name.text() == "My film.mp4"
    assert "1 thing to look at" in words
    assert "Black flash" in words
    assert "0:01" in words
    assert "00:00:01:15" in words
    assert "close the gap" in words
    assert "320 x 180 (wide)" in words


def test_second_video_replaces_the_first(window, tmp_path):
    window.check(make_clip(tmp_path / "bad.mp4", "eq(n,45)"))
    wait_for_result(window)
    window.check(make_clip(tmp_path / "good.mp4"))
    wait_for_result(window)
    words = words_on(window.review.scroll.widget())
    assert window.review.title.text() == "No black gaps or sound problems found"
    assert "Black flash" not in words


def test_a_file_that_is_not_a_video(window, tmp_path):
    file = tmp_path / "essay.mp4"
    file.write_text("This is not a video")
    window.check(str(file))
    wait_for_result(window)
    assert window.pages.currentWidget() is window.error
    assert "not a video file" in window.error.words.text()


def test_an_unexpected_error_is_said_in_plain_words(window, tmp_path, monkeypatch, capfd):
    def fail(*args):
        raise RuntimeError("surprise in C:/Users/someone")
    monkeypatch.setattr(worker, "check_video", fail)
    window.check(str(tmp_path / "a.mp4"))
    wait_for_result(window)
    assert window.pages.currentWidget() is window.error
    assert window.error.words.text() == batch.UNEXPECTED
    assert "surprise" in capfd.readouterr().err  # for whoever runs it from a terminal


def test_results_that_can_not_be_shown_do_not_leave_it_checking(
        window, tmp_path, monkeypatch):
    def fail(*args, **more):
        raise RuntimeError("surprise")
    monkeypatch.setattr(window.review, "show_report", fail)
    window.check(make_clip(tmp_path / "a.mp4"))
    wait_for_result(window)
    assert window.pages.currentWidget() is window.error
    assert window.error.words.text() == batch.UNEXPECTED
    assert window.last is None  # nothing to open again


def test_a_video_with_less_than_one_frame_a_second_can_be_shown(window):
    # A slide show saved as a video. Counting frames within a second can't work.
    slow = MediaInfo(Path("slides.mp4"), 1920, 1080, Fraction(1, 4), False, 60.0,
                     "h264", None, ())
    flash = Finding("Black", "gap", Outcome.REVIEW, "", Section(3, 4, 12.0, 16.0))
    window.review.show_report(Report(slow, (flash,)))
    words = words_on(window.review)
    assert "0:12" in words
    assert "in your editor" not in words  # no timecode, as it would be wrong


def test_choosing_the_same_file_again_compares_it_like_dropping_does(
        window, tmp_path, monkeypatch):
    video = make_clip(tmp_path / "film.mp4", "eq(n,45)")
    window.check(video)
    wait_for_result(window)
    first = window.last
    monkeypatch.setattr(QFileDialog, "getOpenFileName", lambda *a: (video, ""))
    window.go_to_start()
    window.start.choose.click()  # exported again over the old file
    wait_for_result(window)
    assert window.last_before is first
    assert "There was 1 last time." in words_on(window.review)


def test_enter_opens_a_problem_from_the_list(window, tmp_path):
    window.check(make_clip(tmp_path / "a.mp4", "eq(n,45)"))
    wait_for_result(window)
    issue = window.review.issues[0]
    pressed = []
    issue.row.clicked.connect(lambda: pressed.append(True))
    issue.row.setFocus()
    QTest.keyClick(issue.row, Qt.Key.Key_Return)
    assert pressed == [True]


def test_details_do_not_say_mono_matches_when_stereo_was_asked_for(window):
    info = MediaInfo(Path("clip.mp4"), 1920, 1080, Fraction(30), False, 60.0, "h264",
                     None, (AudioInfo("aac", 1, 48000),))
    rules = Assignment("Film", ExpectedSpecs(needs_sound=True, channels=2, longest=90))
    window.review.show_report(
        Report(info, (), rules, tuple(compare_specs(info, rules.expected))))
    assert "Mono, 48 kHz, matches the assignment" not in words_on(window.review)
    assert any(b.text() == "Video details (1 matches the assignment)"
               for b in window.review.findChildren(QPushButton))


def test_cancel_goes_back_to_the_start(window, tmp_path):
    window.check(make_clip(tmp_path / "long.mp4", seconds=20, size="1280x720"))
    wait_for_result(window, after_start=window.checking.cancel.click)
    assert window.pages.currentWidget() is window.start


def test_closing_the_window_stops_the_check(window, tmp_path):
    window.check(make_clip(tmp_path / "long.mp4", seconds=20, size="1280x720"))
    window.close()
    assert window.worker is None or window.worker.isFinished()


def drop(window, path):
    data = QMimeData()
    data.setUrls([QUrl.fromLocalFile(str(path))])
    window.dropEvent(QDropEvent(
        QPointF(10, 10), Qt.DropAction.CopyAction, data,
        Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier))


def test_dropping_a_file_checks_it(window, tmp_path):
    drop(window, make_clip(tmp_path / "dropped.mp4"))
    wait_for_result(window)
    assert window.bar.file_name.text() == "dropped.mp4"


def test_every_kind_of_finding_has_words():
    def section(start, end):
        return Section(start, end, start / 30, end / 30)

    scans = [
        BlackScan(300, fully=(section(0, 9), section(50, 51), section(100, 145),
                              section(290, 300)),
                  mostly=(section(200, 202),), half=(section(200, 202),),
                  had_errors=True),
        BlackScan(300, fully=(section(50, 51),), fades=(section(50, 51),)),
        BlackScan(300, fully=(section(0, 300),)),
    ]
    cards = [wording.describe(f, INFO) for scan in scans for f in check_black(scan)]
    assert [card.title for card in cards] == [
        "Black flash",
        "Black flash behind text",
        "Black screen",
        "Part of the picture can't be read",
        "Black at the start",
        "Black at the end",
        "Fade through black",
        "The whole video is black",
    ]
    assert all(card.why and card.how for card in cards)
    assert "for 1.5 seconds" in cards[2].why
    assert [card.level for card in cards] == [
        "fix", "fix", "check", "check", "note", "note", "note", "fix"]


SINGLE_WORD_KINDS = {"gap", "silence", "border", "distorted", "surround"}


def test_every_kind_that_a_check_can_report_has_words():
    # A kind without words would be an error on screen, in front of a student.
    code = "".join(file.read_text(encoding="utf-8") for file in sorted(
        (Path(batch.__file__).parent / "checks").glob("*.py")))
    kinds = set(re.findall(r'"([a-z]+(?:_[a-z]+)+)"', code)) | SINGLE_WORD_KINDS
    for start in re.findall(r'f"([a-z]+_)\{side\}"', code):  # such as only_left
        kinds |= {f"{start}left", f"{start}right"}
    assert len(kinds) == 29, "a kind was added or removed, so check its words too"
    place = Section(30, 90, 1.0, 3.0)
    for kind in sorted(kinds):
        card = wording.describe(Finding("Sound", kind, Outcome.REVIEW, "", place), INFO)
        assert card.title and card.why and card.how, kind


def test_finds_sound_that_drops_out(window, tmp_path):
    window.check(make_clip(tmp_path / "a.mp4", seconds=6,
                           sound="sine,volume=0:enable='between(t,2,4)'"))
    wait_for_result(window)
    words = words_on(window.review)
    assert "1 thing to look at" in words
    assert "No sound" in words
    assert "0:02" in words
    assert "for 2 seconds" in words


def test_every_kind_of_silence_has_words():
    def section(start, end):
        return Section(start * 30, end * 30, float(start), float(end))

    scans = [
        SoundScan(60.0, silent=(section(0, 2), section(10, 13), section(57, 60)),
                    had_errors=True),
        SoundScan(60.0, silent=(section(0, 60),)),
        SoundScan(60.0, has_track=False),
    ]
    cards = [wording.describe(f, INFO) for scan in scans for f in check_silence(scan)]
    assert [card.title for card in cards] == [
        "No sound",
        "Some of the sound can't be read",
        "Silence at the start",
        "Silence at the end",
        "The whole video is silent",
        "This video has no sound",
    ]
    assert all(card.why and card.how for card in cards)


def test_finds_sound_on_one_side(window, tmp_path):
    window.check(make_clip(tmp_path / "a.mp4", seconds=4,
                           sound="sine,pan=stereo|c0=c0|c1=0*c0"))
    wait_for_result(window)
    words = words_on(window.review)
    assert "1 thing to look at" in words
    assert "All the sound is on the left" in words


def test_problems_are_listed_in_time_order():
    def finding(start):
        return Finding("", "", Outcome.REVIEW, "", Section(0, 1, start, start + 1))

    whole_video = Finding("", "", Outcome.REVIEW, "")
    report = Report(INFO, (finding(57), finding(5), whole_video))
    assert report.to_review == [whole_video, finding(5), finding(57)]


def test_nothing_is_squashed_in_the_smallest_window(window):
    window.setAttribute(Qt.WidgetAttribute.WA_DontShowOnScreen)
    window.use_assignment(Assignment("Film", ExpectedSpecs(needs_sound=True)))
    window.resize(window.minimumSize())
    window.show()
    QApplication.processEvents()
    drop = window.start.drop
    assert drop.height() >= drop.minimumSizeHint().height()


def test_one_sided_sound_has_words():
    section = Section(300, 450, 10.0, 15.0)
    for side in ("left", "right"):
        finding = Finding("Sides", f"only_{side}", Outcome.REVIEW, "", section)
        card = wording.describe(finding, INFO)
        assert (card.title, card.at) == (f"Sound only on the {side}", "0:10")
        assert "It lasts 5 seconds" in card.why


def test_lopsided_sound_has_words():
    for side in ("left", "right"):
        finding = Finding("Sides", f"louder_{side}", Outcome.REVIEW, "",
                          Section(300, 600, 10.0, 20.0))
        card = wording.describe(finding, INFO)
        assert card.title == f"Much louder on the {side}" and card.why and card.how


def test_clock():
    assert [wording.clock(s) for s in (0, 75.9, 3671)] == ["0:00", "1:15", "1:01:11"]


def test_teacher_makes_an_assignment_and_student_uses_it(
        window, tmp_path, monkeypatch):
    file = tmp_path / "Short film.videoqc"
    monkeypatch.setattr(QFileDialog, "getSaveFileName", lambda *a: (str(file), ""))
    window.edit_assignment()
    window.form.name.setText("Short film")
    window.form.longest.setText("0:01")
    window.form.size.setCurrentText("1920 x 1080 (wide, Full HD)")
    window.form.sound.setChecked(True)
    window.form.save.click()
    assert window.pages.currentWidget() is window.start
    assert "Share that file" in words_on(window.start)

    student = MainWindow()
    drop(student, file)
    assert "up to 0:01, 1920 x 1080, with sound" in words_on(student.start)
    student.check(make_clip(tmp_path / "mine.mp4", seconds=3, sound=""))
    wait_for_result(student)
    words = words_on(student.review)
    assert "3 things to look at" in words
    assert "asks for up to 0:01. Yours is 0:03" in words
    assert "asks for 1920 x 1080. Yours is 320 x 180" in words
    assert "There is no sound" in words
    assert "This video has no sound" not in words  # already said
    student.close()


def test_a_video_that_matches_says_so(window, tmp_path):
    window.use_assignment(Assignment("Promo", ExpectedSpecs(
        resolution=(320, 180), frame_rate=Fraction(30))))
    window.check(make_clip(tmp_path / "good.mp4"))
    wait_for_result(window)
    words = words_on(window.review)
    assert "Matches the assignment settings" in words
    assert any("2 match the assignment" in b.text()
               for b in window.review.findChildren(QPushButton))


def test_form_explains_a_mistake_and_keeps_what_was_typed(window):
    window.edit_assignment()
    window.form.save.click()
    assert "Give the assignment a name" in window.form.problem.text()
    window.form.name.setText("Promo")
    window.form.save.click()
    assert "at least one thing" in window.form.problem.text()
    window.form.shortest.setText("5")
    window.form.save.click()
    assert "like 1:30" in window.form.problem.text()
    assert window.pages.currentWidget() is window.form
    assert window.form.name.text() == "Promo"


def test_editing_keeps_settings_that_are_not_on_the_list(window):
    unusual = Assignment("Old TV", ExpectedSpecs(
        resolution=(720, 576), frame_rate=Fraction(50), shortest=30))
    window.use_assignment(unusual)
    window.edit_assignment()
    assert window.form.assignment() == unusual
    shape = Assignment("Wide", ExpectedSpecs(
        shape=Fraction(21, 9), no_bars=True, loudness=(-20, -15), highest_peak=-3,
        channels=2))
    window.use_assignment(shape)
    window.edit_assignment()
    assert window.form.assignment() == shape


def test_a_bad_assignment_replaces_the_old_one(window, tmp_path):
    window.use_assignment(Assignment("Old", ExpectedSpecs(needs_sound=True)))
    bad = tmp_path / "bad.videoqc"
    bad.write_text("oops")
    drop(window, bad)
    assert window.assignment is None
    assert "Ask your teacher for a new copy" in words_on(window.start)


def test_every_unmet_rule_has_words():
    video = MediaInfo(Path("a.mp4"), 640, 480, Fraction(25), False, 5.0, "h264",
                      None, ())
    unknown = MediaInfo(Path("a.mp4"), 640, 480, None, False, None, "h264", None, ())
    rules = ExpectedSpecs((1920, 1080), Fraction(30), None, 60, 90, True,
                          Fraction(16, 9), True, (-16, -12), -1, 2)
    for info in (video, unknown):
        results = compare_specs(info, rules, Measured(("at the left and right",), -30.0, 0.5))
        cards = [wording.describe_unmet(result) for result in results]
        assert len(cards) == 6 and all(card.why and card.how for card in cards)
    silent = ExpectedSpecs(loudness=(-16, -12), highest_peak=-1, channels=2)
    for measured in (Measured(), Measured(None, -30.0, 0.5)):
        cards = [wording.describe_unmet(r) for r in compare_specs(video, silent, measured)]
        assert len(cards) == 3 and all(card.why and card.how for card in cards)


def test_picking_a_problem_goes_to_it(window, tmp_path):
    window.check(make_clip(tmp_path / "a.mp4", "eq(n,45)", seconds=6,
                           sound="sine,volume=0:enable='between(t,3,5)'"))
    wait_for_result(window)
    review = window.review
    assert [issue.card.title for issue in review.issues] == ["Black flash", "No sound"]
    assert not review.issues[0].more.isHidden()  # the most serious one is open
    assert review.picture.words == "The picture is black here"
    review.issues[1].row.click()
    assert review.issues[0].more.isHidden()
    assert not review.issues[1].more.isHidden()
    assert review.time.text() == "0:03 of 0:06"
    review.timeline.picked.emit(0, 1.5)
    assert review.time.text() == "0:01 of 0:06"


def test_clicking_an_open_problem_closes_it_again(window, tmp_path):
    window.check(make_clip(tmp_path / "a.mp4", "eq(n,45)", seconds=6,
                           sound="sine,volume=0:enable='between(t,3,5)'"))
    wait_for_result(window)
    review = window.review
    review.issues[1].row.click()
    asked = []
    review.look.connect(asked.append)
    review.issues[1].row.click()
    assert all(issue.more.isHidden() for issue in review.issues)
    assert review.timeline.open == -1
    assert review.time.text() == "0:03 of 0:06" and not asked  # the picture stays
    review.issues[1].row.click()
    assert not review.issues[1].more.isHidden()
    # A marker always opens its problem, even one that is open already.
    review.timeline.picked.emit(1, 3.0)
    assert not review.issues[1].more.isHidden()


def test_a_corrected_version_says_what_was_fixed(window, tmp_path, monkeypatch):
    window.check(make_clip(tmp_path / "v1.mp4", "eq(n,45)"))
    wait_for_result(window)
    better = make_clip(tmp_path / "v2.mp4")
    monkeypatch.setattr(QFileDialog, "getOpenFileName", lambda *a: (better, ""))
    window.review.main.click()
    assert window.pages.currentWidget() is window.start
    assert "from v1.mp4 are fixed" in words_on(window.start)
    window.start.choose.click()
    wait_for_result(window)
    words = words_on(window.review)
    assert "The problem is fixed" in words
    assert "Compared with v1.mp4" in words
    assert "Fixed" in words
    # A different video, dropped in, isn't a new version of that one.
    window.open_file(make_clip(tmp_path / "other.mp4"))
    wait_for_result(window)
    assert "fixed" not in words_on(window.review).lower()


def test_last_check_can_be_opened_again(window, tmp_path):
    assert window.start.last.isHidden()
    window.check(make_clip(tmp_path / "a.mp4", "eq(n,45)"))
    wait_for_result(window)
    window.go_to_start()
    assert not window.start.last.isHidden()
    window.start.last.click()
    assert window.pages.currentWidget() is window.review
    assert "Black flash" in words_on(window.review)


def loud(*starts):
    return tuple(
        Finding("Loudness", "too_loud", Outcome.REVIEW, "",
                Section(round(start * 30), round(start * 30) + 30, start, start + 1))
        for start in starts)


def test_a_sound_problem_that_repeats_shares_one_card(window):
    review = window.review
    review.show_report(Report(INFO, loud(5.0, 20.0)))
    assert [issue.card.at for issue in review.issues] == ["0:05", "0:20"]

    review.show_report(Report(INFO, loud(5.0, 20.0, 40.0)))
    [issue] = review.issues
    assert issue.card.at == "3 places"
    assert "jumps up in 3 places" in issue.card.why
    assert review.title.text() == "1 thing to look at"
    # Each time can be opened, from the list or from the timeline.
    links = next(label for label in issue.findChildren(QLabel) if "href" in label.text())
    links.linkActivated.emit("20.0")
    assert review.time.text() == "0:20 of 1:00"
    timeline = review.timeline
    assert timeline.marker_at(QPointF(timeline.x(40.0), 5)).spots == ((0, 40.0),)
    assert timeline.marker_at(QPointF(timeline.x(30.0), 5)) is None


def test_crowded_markers_share_one(window, monkeypatch):
    # 5.0, 5.5 and 6.0 are almost on top of each other, and 5.5 is the most serious.
    gap = Finding("Black", "gap", Outcome.REVIEW, "", Section(165, 167, 5.5, 5.57))
    review = window.review
    review.show_report(Report(INFO, (gap, *loud(5.0, 6.0, 30.0))))
    timeline = review.timeline
    timeline.resize(600, timeline.height())
    crowded, alone = timeline.markers()
    assert (crowded.level, len(crowded.spots)) == ("fix", 3)
    assert (alone.level, len(alone.spots)) == ("check", 1)
    assert timeline.words(crowded).startswith("Black flash at 0:05\n")
    assert timeline.words(alone).endswith("at 0:30")

    # Each click goes to the next place, the most serious first, then around again.
    went = []
    timeline.picked.connect(lambda number, seconds: went.append(seconds))
    for _ in range(4):
        QTest.mouseClick(timeline, Qt.MouseButton.LeftButton,
                         pos=QPoint(round(crowded.x), 10))
    assert went == [5.5, 5.0, 6.0, 5.5]


def test_markers_never_overlap_or_leave_the_timeline(window):
    review = window.review
    review.show_report(Report(INFO, loud(*(n * 0.7 for n in range(85)))))
    timeline = review.timeline
    for width in range(300, 1100, 7):
        timeline.resize(width, timeline.height())
        markers = timeline.markers()
        assert sum(len(marker.spots) for marker in markers) == 85  # none are lost
        assert markers[-1].area.right() <= width
        for left, right in zip(markers, markers[1:]):
            # The background may touch the next one, but the number may not.
            assert left.x + 9 + NUMBER < right.x - 9


def test_a_repeating_problem_that_is_gone_counts_once(window):
    before = Report(INFO, loud(5.0, 20.0, 40.0))
    window.review.show_report(Report(INFO, ()), before)
    assert window.review.title.text() == "The problem is fixed"


def shown(review):
    return [heading.text() for heading, _ in review.headings if not heading.isHidden()]


def test_a_problem_can_be_dismissed_and_put_back(window, tmp_path):
    window.check(make_clip(tmp_path / "a.mp4", "eq(n,45)", seconds=6,
                           sound="sine,volume=0:enable='between(t,3,5)'"))
    wait_for_result(window)
    review = window.review
    assert shown(review) == ["To fix (1)", "To check (1)"]

    wait_until(lambda: review.timeline.wave)
    review.issues[1].turn.click()
    assert review.timeline.wave  # it doesn't have to be read again
    assert shown(review) == ["To fix (1)", "Dismissed (1)"]
    assert review.title.text() == "1 thing to look at"
    timeline = review.timeline
    assert timeline.marker_at(QPointF(timeline.x(3.0), 5)) is None

    review.issues[0].turn.click()
    assert review.title.text() == "Nothing left to look at"
    assert "You dismissed 2" in review.words.text()
    # It is still there after leaving and coming back.
    window.go_to_start()
    window.open_last_check()
    assert shown(review) == ["Dismissed (2)"]
    review.issues[1].row.click()
    assert "drops out" in review.issues[1].card.why
    review.issues[1].turn.click()
    assert shown(review) == ["To check (1)", "Dismissed (1)"]
    assert window.last.to_review[0].kind == "silence"


def test_what_the_assignment_asks_for_can_not_be_dismissed(window, tmp_path):
    window.use_assignment(Assignment("Promo", ExpectedSpecs(longest=1)))
    window.check(make_clip(tmp_path / "a.mp4", seconds=4))
    wait_for_result(window)
    [issue] = window.review.issues
    assert issue.card.title == "The length doesn't match"
    assert not hasattr(issue, "turn")


def test_dismissing_is_not_called_fixing():
    before = Report(INFO, loud(5.0))
    after = Report(INFO, loud(9.0))
    assert fixed(before, after.dismiss(after.findings)) == []


def test_filters_only_show_for_a_long_list(window):
    def report(count):
        return Report(INFO, tuple(
            Finding("Silence" if n % 2 else "Black", "silence" if n % 2 else "gap",
                    Outcome.REVIEW, "", Section(n, n + 1, float(n), n + 1.0))
            for n in range(count)))

    review = window.review
    review.show_report(report(3))
    assert review.filters.isHidden()
    review.show_report(report(8))
    assert not review.filters.isHidden()
    next(b for b in review.choices.buttons() if b.text() == "Sound").click()
    shown = [issue.card.group for issue in review.issues if not issue.isHidden()]
    assert shown == ["Sound"] * 4
    # The black flashes are what needs fixing, and they are all hidden now.
    assert [heading.isHidden() for heading, _ in review.headings] == [True, False]


def test_every_page_fits_the_smallest_window(window):
    for page in (window.start, window.form, window.checking, window.review,
                 window.error):
        needs = page.minimumSizeHint()
        assert needs.width() <= window.minimumWidth()
        assert needs.height() + window.bar.sizeHint().height() <= window.minimumHeight()


def test_still_picture_comes_from_the_right_time(tmp_path):
    clip = Path(make_clip(tmp_path / "a.mp4", "gte(n,30)"))

    def brightest(seconds):
        image = QImage.fromData(grab_still(clip, seconds))
        return max(image.pixelColor(x, 90).lightness() for x in range(0, 320, 20))

    assert brightest(0.5) > 60
    assert brightest(1.5) < 20
    assert grab_still(clip, 99) == b""  # nothing there


def test_wave_shows_each_side(tmp_path):
    clip = Path(make_clip(tmp_path / "a.mp4", seconds=4,
                          sound="sine,pan=stereo|c0=c0|c1=0*c0"))
    wave = read_wave(clip, 4.0)
    assert len(wave.left) == len(wave.right) == 240
    assert wave.left[120] > 0.05
    assert wave.right[120] < 0.01


def test_switching_videos_quickly_is_safe(window, tmp_path):
    clip = Path(make_clip(tmp_path / "a.mp4"))
    pictures = []
    window.previews.picture.connect(pictures.append)
    window.previews.open(clip)
    window.previews.show(0.5)
    # It finishes, but its message isn't handled until the next one is running.
    window.previews.still.wait()
    window.previews.open(clip)
    window.previews.show(0.5)
    loop = QEventLoop()
    QTimer.singleShot(1000, loop.quit)
    loop.exec()
    assert len(pictures) == 1 and not pictures[0].isNull()
    assert window.previews.still is None


def wait_until(check, seconds=10):
    loop = QEventLoop()
    timer = QTimer()
    timer.timeout.connect(lambda: check() and loop.quit())
    timer.start(20)
    QTimer.singleShot(seconds * 1000, loop.quit)
    loop.exec()
    timer.stop()
    assert check(), "it never happened"


def test_plays_a_problem_from_just_before_it(window, tmp_path):
    clip = Path(make_clip(tmp_path / "a.mp4", seconds=8,
                          sound="sine,volume=0:enable='between(t,5,7)'"))
    window.check(str(clip))
    wait_for_result(window)
    review = window.review
    times = []
    review.player.moved.connect(times.append)
    review.play.click()
    assert review.play.text() == "Pause"
    wait_until(lambda: times and times[-1] > 3.4)
    assert min(times) > 2.5  # the problem is at 5, and it starts 2 seconds early
    assert review.screen.currentWidget() is review.video
    review.play.click()
    assert review.play.text() == "Play"
    assert review.timeline.now == times[-1]  # stays where it was paused
    assert review.screen.currentWidget() is review.picture
    assert not review.picture.image.isNull()  # and still shows that frame
    # A student can now export over the old file, even though the app is open.
    # A busy computer can take a moment to finish reading the still picture.
    def moved():
        with suppress(PermissionError, FileNotFoundError):
            clip.rename(tmp_path / "moved.mp4")
        return not clip.exists()
    wait_until(moved)


def test_playing_stops_when_leaving_the_results(window, tmp_path):
    window.setAttribute(Qt.WidgetAttribute.WA_DontShowOnScreen)
    window.show()
    window.check(make_clip(tmp_path / "a.mp4", "eq(n,45)", seconds=4))
    wait_for_result(window)
    window.review.play.click()
    assert window.review.player.playing
    window.go_to_start()
    assert not window.review.player.playing


def test_playing_to_the_end_stops_there(window, tmp_path):
    window.check(make_clip(tmp_path / "a.mp4", seconds=2))
    wait_for_result(window)
    window.review.timeline.moved.emit(1.2)
    window.review.play.click()
    wait_until(lambda: not window.review.player.playing)
    assert window.review.time.text() == "0:02 of 0:02"


def test_jumping_while_playing_waits_for_the_right_place(window, tmp_path):
    window.check(make_clip(tmp_path / "a.mp4", seconds=12))
    wait_for_result(window)
    review = window.review
    review.play.click()
    wait_until(lambda: review.player.showing)
    for seconds in (3.0, 5.0, 8.0):  # as when dragging
        review.timeline.moved.emit(seconds)
    # The same screen stays, because swapping it can flash. The still goes on it.
    swaps = []
    review.screen.currentChanged.connect(swaps.append)
    assert review.screen.currentWidget() is review.video
    assert review.player.playing and not review.player.showing
    assert review.timeline.now == 8.0
    times = []
    review.player.moved.connect(times.append)
    wait_until(lambda: len(times) > 3)
    assert not swaps
    assert 7.7 < min(times) and max(times) < 9.5


def test_the_sound_comes_back_cleanly_after_a_jump(window, tmp_path):
    window.check(make_clip(tmp_path / "a.mp4", seconds=12))
    wait_for_result(window)
    review = window.review
    review.player.volume = 0.001  # too quiet to bother anyone
    sound = review.player.player.audioOutput
    review.play.click()
    wait_until(lambda: review.player.showing)
    wait_until(lambda: sound().volume() == pytest.approx(0.001))
    awake = review.player.awake
    review.timeline.moved.emit(8.0)
    assert sound().volume() == 0
    wait_until(lambda: review.player.showing)
    shown = time.monotonic()
    wait_until(lambda: sound().volume() > 0)
    assert time.monotonic() - shown > 0.1  # it can cut in and out at first
    wait_until(lambda: sound().volume() == pytest.approx(0.001))
    assert review.player.awake is awake  # or some speakers would doze off
    review.play.click()
    assert review.player.awake is None


def test_picking_a_problem_while_playing_starts_just_before_it(window, tmp_path):
    window.check(make_clip(tmp_path / "a.mp4", "eq(n,240)", seconds=12))
    wait_for_result(window)
    review = window.review
    review.play.click()
    wait_until(lambda: review.player.showing)
    asked = []
    review.look.connect(asked.append)
    review.pick(0)
    assert asked == [pytest.approx(6, abs=0.05)]  # the problem is at 8
    wait_until(lambda: review.player.showing)
    assert review.timeline.now < 7


def test_jumping_to_the_end_while_playing_stops_there(window, tmp_path):
    window.check(make_clip(tmp_path / "a.mp4", seconds=4))
    wait_for_result(window)
    window.review.play.click()
    wait_until(lambda: window.review.player.showing)
    window.review.timeline.moved.emit(4.0)
    wait_until(lambda: not window.review.player.playing)
    assert window.review.time.text() == "0:04 of 0:04"


def test_pausing_while_it_goes_elsewhere_stays_there(window, tmp_path):
    window.check(make_clip(tmp_path / "a.mp4", seconds=8))
    wait_for_result(window)
    review = window.review
    review.play.click()
    wait_until(lambda: review.player.showing)
    review.timeline.moved.emit(5.0)
    review.play.click()
    assert not review.player.playing
    assert review.timeline.now == 5.0
    assert review.screen.currentWidget() is review.picture


def test_playing_a_file_that_has_gone_explains_it(window, tmp_path):
    clip = Path(make_clip(tmp_path / "a.mp4"))
    window.check(str(clip))
    wait_for_result(window)
    window.previews.stop()
    clip.unlink()
    window.review.play.click()
    wait_until(lambda: not window.review.player.playing)
    assert "can't be played" in window.review.picture.words


def test_check_another_video_goes_to_the_start(window, tmp_path):
    window.check(make_clip(tmp_path / "good.mp4"))
    wait_for_result(window)
    window.review.main.click()
    assert window.pages.currentWidget() is window.start
    assert "Drop your finished video here" in words_on(window.start)


def test_cancelling_a_new_version_can_be_tried_again(window, tmp_path):
    window.check(make_clip(tmp_path / "v1.mp4", "eq(n,45)"))
    wait_for_result(window)
    window.review.main.click()
    window.open_file(make_clip(tmp_path / "v2.mp4", seconds=20, size="1280x720"))
    wait_for_result(window, after_start=window.checking.cancel.click)
    assert "from v1.mp4 are fixed" in words_on(window.start)
    window.go_to_start()
    assert "v1.mp4" not in words_on(window.start)


def test_video_details_open_and_close(window, tmp_path):
    window.check(make_clip(tmp_path / "a.mp4"))
    wait_for_result(window)
    opener = next(b for b in window.review.findChildren(QPushButton)
                  if b.text() == "Video details")
    size = next(label for label in window.review.findChildren(QLabel)
                if label.text() == "320 x 180 (wide)")
    assert not size.isVisibleTo(window)
    opener.click()
    assert size.isVisibleTo(window)
    words = words_on(window.review)
    assert "30 fps" in words
    assert "Mono, 44.1 kHz" in words
    assert "MPEG4 and AAC" in words
    opener.click()
    assert not size.isVisibleTo(window)


def drop_all(window, *paths):
    data = QMimeData()
    data.setUrls([QUrl.fromLocalFile(str(path)) for path in paths])
    window.dropEvent(QDropEvent(
        QPointF(10, 10), Qt.DropAction.CopyAction, data,
        Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier))


def test_a_video_is_not_checked_when_its_assignment_can_not_be_read(window, tmp_path):
    # Checking it without the assignment could look like it matched.
    bad = tmp_path / "bad.videoqc"
    bad.write_text("oops")
    drop_all(window, bad, make_clip(tmp_path / "a.mp4"))
    assert window.worker is None
    assert window.pages.currentWidget() is window.start
    assert "Ask your teacher for a new copy" in words_on(window.start)


def test_never_says_fixed_when_it_could_not_look(window):
    before = Report(INFO, (Finding("", "all_left", Outcome.REVIEW, ""),))
    window.review.show_report(
        Report(INFO, (Finding("", "surround", Outcome.PASS, ""),)), before)
    words = words_on(window.review)
    assert "fixed" not in words.lower()
    assert "No black gaps or sound problems found" in words
    assert "Surround sound" in words


def test_the_last_check_is_not_compared_with_what_comes_next(window, tmp_path):
    window.check(make_clip(tmp_path / "v1.mp4", "eq(n,45)"))
    wait_for_result(window)
    window.review.main.click()
    window.start.last.click()  # changed their mind
    window.open_file(make_clip(tmp_path / "other.mp4"))
    wait_for_result(window)
    assert "fixed" not in words_on(window.review).lower()


def test_the_end_of_the_timeline_shows_the_last_picture(window, tmp_path):
    window.check(make_clip(tmp_path / "a.mp4"))
    wait_for_result(window)
    asked = []
    window.review.look.connect(asked.append)
    window.review._see(window.review.duration)
    assert not QImage.fromData(grab_still(tmp_path / "a.mp4", asked[-1])).isNull()
    # Nothing came back, so keep what is there. Black would look like a mistake.
    window.review.picture.show_image(QImage(4, 4, QImage.Format.Format_RGB32))
    window.review.show_still(QImage())
    assert not window.review.picture.image.isNull()


def test_help_can_be_read_on_a_small_screen(window):
    help_window = HelpWindow(window)
    help_window.resize(help_window.width(), 400)
    help_window.show()
    QApplication.processEvents()
    for label in help_window.findChildren(QLabel):
        assert label.height() >= label.heightForWidth(label.width()), label.text()
    close = help_window.findChild(QPushButton, "main")
    assert close.geometry().bottom() < 400
    help_window.close()


def test_help_says_which_version_this_is(window):
    # A teacher has to be able to tell a student which version to use.
    help_window = HelpWindow(window)
    assert f"Video QC {__version__}" in words_on(help_window)
    assert re.fullmatch(r"\d+\.\d+\.\d+", __version__)
    help_window.close()


def test_details_count_the_rows_that_match(window):
    info = MediaInfo(Path("clip.mp4"), 1920, 1080, Fraction(30), False, 60.0, "h264",
                     None, (AudioInfo("aac", 2, 48000),))
    rules = Assignment("Film", ExpectedSpecs(needs_sound=True, channels=2, longest=90))
    window.review.show_report(
        Report(info, (), rules, tuple(compare_specs(info, rules.expected))))
    words = words_on(window.review)
    assert words.count("matches the assignment") == 2
    assert any(b.text() == "Video details (2 match the assignment)"
               for b in window.review.findChildren(QPushButton))


def test_a_dismissed_problem_is_not_red(window):
    finding = Finding("Black", "gap", Outcome.REVIEW, "", Section(165, 167, 5.5, 5.57))
    window.review.show_report(Report(INFO, (finding,), dismissed=frozenset({finding})))
    [label] = [label for label in window.review.findChildren(QLabel)
               if label.text() == "Dismissed"]
    assert label.property("tone") == "quiet"


def test_a_video_that_does_not_say_how_long_it_is(window, tmp_path):
    # Recordings made in a web browser are often saved like this.
    video = tmp_path / "recording.mkv"
    subprocess.run(
        ["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "testsrc2=s=320x180:r=30:d=4",
         "-c:v", "mpeg4", "-live", "1", str(video)], check=True)
    assert read_media_info(video).duration is None
    window.check(str(video))
    wait_for_result(window)
    assert window.last.info.duration == pytest.approx(4, abs=0.1)
    assert window.review.time.text().endswith("of 0:04")


def test_closing_just_as_a_check_ends_starts_nothing_new(window, tmp_path):
    window.check(make_clip(tmp_path / "clip.mp4"))
    window.worker.wait()  # it has finished, but the window hasn't been told yet
    window.close()
    looked = []
    window.previews.open = lambda path: looked.append(path)
    QApplication.processEvents()
    assert not looked  # a program that ends while this is running crashes
