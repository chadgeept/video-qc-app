"""Tests the scoring of the fair test, because a wrong score would be worse than none."""

import sys
from pathlib import Path

import pytest

sys.path.append(str(Path(__file__).parent.parent / "experiments/fair_test"))

from fair_test import mark, matches, read_notes  # noqa: E402
from review import count, moments  # noqa: E402

from video_qc.core.findings import Finding, Outcome, Section  # noqa: E402
from video_qc.ui.wording import Card  # noqa: E402


def finding(kind, start=10.0, end=12.0):
    return Finding("Any", kind, Outcome.REVIEW, "", Section(0, 1, start, end))


def card(*findings):
    return Card("check", "", "", "", "", findings=findings)


def mistake(problem, start=10.0, end=12.0):
    return {"problem": problem, "start": start, "end": end}


@pytest.mark.parametrize("start, end, expected", [
    (10, 12, True), (13.9, 15, True), (14.1, 15, False), (5, 8.1, True), (5, 7.9, False)])
def test_a_match_can_be_up_to_two_seconds_away(start, end, expected):
    assert matches(finding("silence", start, end), mistake("no sound")) is expected


def test_the_right_place_with_the_wrong_kind_is_a_miss():
    assert not matches(finding("only_right"), mistake("left only"))
    assert not matches(finding("too_loud"), mistake("too quiet"))


def test_two_warnings_about_one_mistake_find_it_once():
    found, right = mark([card(finding("too_loud")), card(finding("distorted"))],
                        [mistake("too loud"), mistake("too loud", 60, 62)])
    assert found == [True, False]
    assert right == [True, True]


def test_one_card_with_many_places_is_right_if_one_matches():
    found, right = mark([card(finding("too_loud", 50, 52), finding("too_loud")),
                         card(finding("silence", 90, 92))], [mistake("too loud")])
    assert (found, right) == ([True], [True, False])


def test_things_the_app_does_not_check_never_match():
    assert not matches(finding("gap"), mistake("other"))


def test_notes_from_a_spreadsheet_can_be_read(tmp_path):
    (tmp_path / "notes.csv").write_text(
        "video,start,end,problem\nA.mp4,1.5,3,too loud\n", encoding="utf-8-sig")
    assert read_notes(tmp_path)["A.mp4"][0]["start"] == 1.5
    (tmp_path / "notes.csv").write_text("video,start,end,problem\nA.mp4,1,3,blurry\n")
    with pytest.raises(SystemExit):
        read_notes(tmp_path)


RESULT = """01.mp4  found   no sound at 5.0 s, 2.00 s long
01.mp4  no match  Black flash: 16.6 s
02.mp4  no match  Black flash: 16.6 s
02.mp4  no match  No sound: 16.6 s
03.mp4  no match  Much louder than the rest: 1.0 s, 5.0 s
04.mp4  no match  Much louder than the rest: 1.0 s, 5.0 s, 9.0 s
05.mp4  no match  Much louder than the rest: 1.0 s, 7.0 s
Warnings right: 1 of 7. Failed
"""


def test_the_same_warning_in_two_versions_of_a_film_is_judged_once():
    listed = moments(RESULT)
    assert [m["videos"] for m in listed] == [["01", "02"], ["02"], ["03", "04"], ["05"]]
    assert (listed[2]["play"], listed[2]["places"]) == ("04", [1.0, 5.0, 9.0])


def test_only_real_mistakes_are_added_and_each_video_counts():
    lines = count(RESULT, "1: Real mistake\n2: On purpose\n3: Wrong\n4: Not sure\n")
    assert lines[:4] == ["Real mistake: 2", "On purpose: 1", "Wrong: 2", "Not sure: 1"]
    assert lines[-1] == "Warnings right after judging: 3 of 7"


def test_every_warning_needs_an_answer():
    with pytest.raises(SystemExit):
        count(RESULT, "1: Real mistake\n2: no answer yet\n3: Wrong\n4: Wrong\n")
