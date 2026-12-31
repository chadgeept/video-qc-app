"""Tests for assignment files, and for the rules an assignment can set."""

import json
from fractions import Fraction
from pathlib import Path

import pytest

from video_qc import __version__
from video_qc.core.assignment import (
    Assignment, AssignmentError, load_assignment, save_assignment,
)
from video_qc.core.findings import Outcome
from video_qc.core.specs import ExpectedSpecs, compare_specs
from video_qc.core.units import parse_frame_rate, parse_length
from video_qc.media.probe import AudioInfo, MediaInfo

EVERYTHING = Assignment("Documentaire été 🎬", ExpectedSpecs(
    resolution=(1920, 1080), frame_rate=Fraction(24000, 1001),
    shortest=90, longest=3600, needs_sound=True))


def reading(duration=60.0, sound=True):
    audio = (AudioInfo("aac", 2, 48000),) if sound else ()
    return MediaInfo(Path("clip.mp4"), 1920, 1080, Fraction(30), False, duration,
                     "h264", None, audio)


def outcome(info, **expected):
    [result] = compare_specs(info, ExpectedSpecs(**expected))
    return result.outcome


@pytest.mark.parametrize("assignment", [
    EVERYTHING, Assignment("Just sound", ExpectedSpecs(needs_sound=True)),
    Assignment("Phone", ExpectedSpecs(shape=Fraction(9, 16), no_bars=True)),
    Assignment("Festival", ExpectedSpecs(
        loudness=(-18.5, -14), highest_peak=-1, channels=2)),
])
def test_a_saved_assignment_opens_the_same(assignment, tmp_path):
    save_assignment(assignment, tmp_path / "a.videoqc")
    assert load_assignment(tmp_path / "a.videoqc") == assignment


@pytest.mark.parametrize("content", [
    "", "not json", "[]", "[" * 9000, "{}", '{"format": 1}',
    '{"format": 1, "name": "No rules"}',
    '{"format": 1, "name": 5, "needs_sound": true}',
    '{"format": 1, "name": "A", "needs_sound": "yes"}',
    '{"format": 1, "name": "A", "longest": 120}',
    '{"format": 1, "name": "A", "shape": "wide"}',
    '{"format": 1, "name": "A", "loudness": [-12, -16]}',
    '{"format": 1, "name": "A", "loudness": -14}',
    '{"format": 1, "name": "A", "loudness": [-16, NaN]}',
    '{"format": 1, "name": "A", "highest_peak": true}',
    '{"format": 1, "name": "A", "highest_peak": 5}',
    '{"format": 1, "name": "A", "channels": []}',
    '{"format": 1, "name": "A", "channels": "loud"}',
    '{"format": 1, "name": "A", "no_bars": 1}',
    '{"format": 1, "name": "A", "shape": "16:9", "resolution": "1920x1080"}',
    '{"format": 1, "name": "A", "frame_rate": "1e999999999"}',
    '{"format": 1, "name": "A", "shortest": "2:00", "longest": "1:00"}',
    '{"format": 1, "name": "A", "needs_sound": true}' + " " * 10_000,
])
def test_a_damaged_file_is_explained(content, tmp_path):
    file = tmp_path / "bad.videoqc"
    file.write_text(content)
    with pytest.raises(AssignmentError, match="Ask your teacher for a new copy"):
        load_assignment(file)


@pytest.mark.parametrize("change", [{"format": 2}, {"no_black": True}])
def test_a_rule_this_version_does_not_know_is_never_skipped(change, tmp_path):
    file = tmp_path / "new.videoqc"
    file.write_text(json.dumps(
        {"format": 1, "name": "A", "needs_sound": True} | change))
    with pytest.raises(AssignmentError, match="different version") as told:
        load_assignment(file)
    assert f"This is version {__version__}." in str(told.value)


def test_a_missing_file_is_explained(tmp_path):
    with pytest.raises(AssignmentError, match="could not be opened"):
        load_assignment(tmp_path / "gone.videoqc")


@pytest.mark.parametrize("seconds, expected", [
    (59.0, Outcome.FAIL), (59.1, Outcome.PASS), (60.0, Outcome.PASS),
    (120.9, Outcome.PASS), (121.0, Outcome.FAIL), (None, Outcome.REVIEW),
])
def test_length_allows_less_than_a_second_either_way(seconds, expected):
    assert outcome(reading(seconds), shortest=60, longest=120) is expected


def test_only_one_end_of_the_length_can_be_set():
    assert outcome(reading(5), longest=60) is Outcome.PASS
    assert outcome(reading(500), shortest=60) is Outcome.PASS


def test_sound():
    assert outcome(reading(), needs_sound=True) is Outcome.PASS
    assert outcome(reading(sound=False), needs_sound=True) is Outcome.FAIL


def test_typed_lengths():
    assert [parse_length(t) for t in ("0:30", " 1:30 ", "90:00", "1:00:00")] == [
        30, 90, 5400, 3600]
    for unclear in ("5", "1:75", "1:5", "soon", ""):
        with pytest.raises(ValueError, match="like 1:30"):
            parse_length(unclear)


def test_a_huge_number_is_refused_quickly():
    with pytest.raises(ValueError):
        parse_frame_rate("1e999999999")
