"""Tests for comparing a video with the specs you expect.

These build the readings by hand, so they need no video files.
"""

from fractions import Fraction
from pathlib import Path

import pytest

from video_qc import cli
from video_qc.core.findings import Outcome, overall
from video_qc.core.specs import ExpectedSpecs, compare_specs
from video_qc.core.units import parse_frame_rate, parse_resolution, parse_sample_rate
from video_qc.media.probe import AudioInfo, MediaInfo

NTSC_24 = Fraction(24000, 1001)


def reading(size=(3840, 2160), rate=NTSC_24, variable=False, sample_rates=(48000,)):
    return MediaInfo(
        path=Path("clip.mov"), width=size[0], height=size[1], frame_rate=rate,
        may_be_variable=variable, duration=1.0, video_codec="prores",
        video_profile="HQ",
        audio=tuple(AudioInfo("pcm_s24le", 2, r) for r in sample_rates),
    )


def outcome(info, **expected):
    return overall(compare_specs(info, ExpectedSpecs(**expected)))


def test_all_specs_met():
    assert outcome(reading(), resolution=(3840, 2160), frame_rate=NTSC_24,
                   sample_rate=48000) is Outcome.PASS


def test_specs_left_out_are_not_judged():
    assert compare_specs(reading(), ExpectedSpecs()) == []
    results = compare_specs(reading(), ExpectedSpecs(frame_rate=NTSC_24))
    assert [r.name for r in results] == ["Frame rate"]


def test_sideways_resolution_fails():
    assert outcome(reading(size=(1080, 1920)), resolution=(1920, 1080)) is Outcome.FAIL


@pytest.mark.parametrize("typed, actual", [
    ("24", NTSC_24), ("23.976", Fraction(24)),
    ("30", Fraction(30000, 1001)), ("60", Fraction(60000, 1001)),
])
def test_nearly_equal_frame_rates_fail(typed, actual):
    assert outcome(reading(rate=actual), frame_rate=parse_frame_rate(typed)) is Outcome.FAIL


def test_variable_or_unknown_frame_rate_needs_review():
    assert outcome(reading(variable=True), frame_rate=NTSC_24) is Outcome.REVIEW
    assert outcome(reading(rate=None), frame_rate=NTSC_24) is Outcome.REVIEW


def test_a_failure_outranks_a_review():
    assert outcome(reading(variable=True), frame_rate=NTSC_24,
                   resolution=(1920, 1080)) is Outcome.FAIL


@pytest.mark.parametrize("rates", [(44100,), (48000, 44100), ()])
def test_every_audio_track_must_match(rates):
    assert outcome(reading(sample_rates=rates), sample_rate=48000) is Outcome.FAIL


@pytest.mark.parametrize("typed, exact", [
    ("23.976", NTSC_24), ("23.98", NTSC_24), ("24000/1001", NTSC_24),
    ("24", Fraction(24)), ("25", Fraction(25)),
    ("29.97", Fraction(30000, 1001)), ("59.94", Fraction(60000, 1001)),
])
def test_typed_frame_rates(typed, exact):
    assert parse_frame_rate(typed) == exact


def test_typed_resolution_and_sample_rate():
    assert parse_resolution("1920 X 1080") == (1920, 1080)
    assert [parse_sample_rate(t) for t in ("48", "48kHz", "48000")] == [48000] * 3
    assert parse_sample_rate("44.1") == 44100


@pytest.mark.parametrize("parse, text", [
    (parse_resolution, "4k"), (parse_resolution, "0x1080"),
    (parse_frame_rate, "fast"), (parse_frame_rate, "0"), (parse_frame_rate, "1/0"),
    (parse_frame_rate, "23976"), (parse_sample_rate, "loud"),
])
def test_unclear_values_are_refused(parse, text):
    with pytest.raises(ValueError, match="Use a"):
        parse(text)


def test_command_line_result(monkeypatch, capsys):
    monkeypatch.setattr(cli, "read_media_info", lambda path: reading())
    assert cli.main(["clip.mov", "--resolution", "3840x2160", "--fps", "23.98"]) == 0
    assert "Result: PASS (checked: resolution, frame rate)" in capsys.readouterr().out
    assert cli.main(["clip.mov", "--fps", "25"]) == 1
    output = capsys.readouterr().out
    assert "NOT MET (expected 25 fps, found 23.976 fps)" in output
    assert "Result: FAIL" in output


def test_command_line_explains_a_bad_value(capsys):
    with pytest.raises(SystemExit) as stopped:
        cli.main(["clip.mov", "--resolution", "4k"])
    assert stopped.value.code == 2
    assert "Use a form like 1920x1080" in capsys.readouterr().err
