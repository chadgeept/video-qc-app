"""Tests for sound that is much too loud, much too quiet, or distorted."""

import subprocess

import pytest

from video_qc.checks.loudness import NAME, _sudden_quiet, check_loudness
from video_qc.cli import main
from video_qc.core.findings import Outcome, Section
from video_qc.media.probe import read_media_info
from video_qc.media.sound import STEP, SoundScan, scan_for_sound
from video_qc.ui import wording

USUAL = -20.0


def scan(*parts, silent=(), peaks=None, average=USUAL):
    """Build a scan from parts, each a loudness and how many seconds it lasts."""
    loudness = [level for level, seconds in parts for _ in range(round(seconds / STEP))]
    return SoundScan(
        len(loudness) * STEP, average=average, loudness=tuple(loudness),
        peaks=tuple(peaks or [-6.0] * len(loudness)),
        silent=tuple(Section(0, 0, start, end) for start, end in silent))


def kinds(made):
    return [finding.kind for finding in check_loudness(made)]


@pytest.mark.parametrize("level, seconds, found", [
    (-7, 1.0, ["too_loud"]),
    (-9, 1.0, []),  # only 11 dB louder
    (-7, 0.3, []),  # a clap or a door
    (-50, 2.0, ["too_quiet"]),
    (-46, 2.0, []),  # a pause, or a quiet scene
    (-50, 1.7, ["too_quiet"]),
    (-50, 1.3, []),  # a pause between two lines
])
def test_one_part_stands_out(level, seconds, found):
    assert kinds(scan((USUAL, 5), (level, seconds), (USUAL, 5))) == found


def test_same_level_is_fine_in_a_video_that_is_usually_that_loud():
    assert kinds(scan((-10, 11), average=-10.0)) == []


def test_fades_are_not_reported():
    assert kinds(scan((-55, 3), (USUAL, 5), (-55, 3))) == []
    # Fading into silence in the middle. The silence check reports that.
    assert kinds(scan((USUAL, 5), (-55, 2), (-120, 3), (USUAL, 5),
                      silent=[(7, 10)])) == []


@pytest.mark.parametrize("quiet_seconds", [8, 20, 25])
def test_long_quiet_part_is_found_even_if_it_is_most_of_the_video(quiet_seconds):
    found = check_loudness(scan((USUAL, 10), (USUAL - 16, quiet_seconds)))
    # Nothing is said about the normal part being too loud.
    assert [finding.kind for finding in found] == ["too_quiet"]
    assert found[0].section.start == pytest.approx(10, abs=0.5)
    assert found[0].section.end == pytest.approx(10 + quiet_seconds, abs=0.5)


def test_smaller_or_shorter_drops_are_normal():
    assert kinds(scan((USUAL, 10), (USUAL - 9, 10), (USUAL, 10))) == []
    assert kinds(scan((USUAL, 10), (USUAL - 16, 3), (USUAL, 10))) == []


def talking(level, seconds):
    """Words 8 dB above the gaps between them, because real sound is never steady."""
    return [(level + rise, 0.5) for _ in range(round(seconds)) for rise in (4, -4)]


@pytest.mark.parametrize("seconds", [5.5, 7, 12])
def test_a_part_that_was_turned_down_is_found_even_if_words_poke_out(seconds):
    # The fair test missed parts like these, a little louder than the rest to begin with.
    found = check_loudness(scan(
        *talking(USUAL, 20), *talking(USUAL + 3, 8), *talking(USUAL + 3 - 16, seconds),
        *talking(USUAL + 3, 8), *talking(USUAL, 20)))
    assert [finding.kind for finding in found] == ["too_quiet"]
    assert found[0].section.start == pytest.approx(28, abs=1.5)
    assert found[0].section.end == pytest.approx(28 + round(seconds), abs=1.5)


def test_the_normal_part_between_two_loud_mistakes_is_not_too_quiet():
    found = kinds(scan(*talking(USUAL, 20), *talking(USUAL + 16, 3), *talking(USUAL, 8),
                       *talking(USUAL + 16, 3), *talking(USUAL, 20)))
    assert "too_loud" in found
    assert "too_quiet" not in found


def test_getting_quieter_slowly_is_not_a_sudden_drop():
    slide = [(USUAL - step / 2, 0.5) for step in range(32)]
    made = scan((USUAL, 60), *slide, *reversed(slide), (USUAL, 60))
    assert _sudden_quiet(USUAL, made) == []


def test_silence_between_two_parts_is_left_to_the_silence_check():
    assert kinds(scan(*talking(USUAL, 20), (-120, 7), *talking(USUAL, 20),
                      silent=[(20, 27)])) == []


def test_quiet_openings_and_endings_that_fade_are_not_reported():
    parts = ((USUAL - 16, 8), (USUAL, 20), (USUAL - 28, 8))
    seconds = round(36 / STEP)
    faded = [-80.0] * 4 + [-6.0] * (seconds - 8) + [-80.0] * 4
    assert kinds(scan(*parts, peaks=faded)) == []
    # The same parts without a fade just start and stop, so they are reported.
    assert kinds(scan(*parts)) == ["too_quiet", "too_quiet"]
    # So is one that ends with the tiny gap that many exports have.
    gap = [-6.0] * (seconds - 1) + [-80.0]
    assert kinds(scan(*parts, peaks=gap)) == ["too_quiet", "too_quiet"]


def test_silence_does_not_count_as_a_long_quiet_part():
    # Both sides of the silence are quiet, but only for a moment.
    made = scan((USUAL, 10), (-40, 2), (-120, 6), (-40, 2), (USUAL, 10),
                silent=[(12, 18)])
    assert kinds(made) == []


def test_staying_at_the_top_is_distortion():
    peaks = [-6.0] * 50 + [-0.4, 0.1] * 10 + [-6.0] * 50
    made = scan((USUAL, 5), (-8, 2), (USUAL, 5), peaks=peaks)
    assert kinds(made) == ["distorted"]  # not reported as too loud as well
    brief = [-6.0] * 50 + [0.0] * 3 + [-6.0] * 67
    assert kinds(scan((USUAL, 12), peaks=brief)) == []


def test_a_big_problem_does_not_hide_a_smaller_one():
    # The average goes up to -10 here, but the usual loudness doesn't.
    made = scan((USUAL, 10), (0, 2), (USUAL, 5), (-7, 1), (USUAL, 5), average=-10.0)
    assert kinds(made) == ["too_loud", "too_loud"]


def test_whole_video_can_be_very_quiet():
    assert kinds(scan((-40, 10), average=-40.0)) == ["all_quiet"]
    assert kinds(scan((-120, 10), average=None)) == []  # that is silence


def test_everything_is_for_a_person_to_judge():
    made = scan((USUAL, 5), (-7, 1), (USUAL, 5), (-55, 2), (USUAL, 5))
    findings = check_loudness(made)
    assert len(findings) == 2
    for finding in findings:
        assert finding.outcome is Outcome.REVIEW
        assert wording.level(finding) == "check"


@pytest.mark.parametrize("volume, expected", [
    ("if(between(t,5,7),5,if(between(t,12,15),0.012,1))",
     {"too_loud": (5, 7), "too_quiet": (12, 15)}),
    ("if(between(t,8,11),60,1)", {"distorted": (8, 11)}),
    ("if(gt(t,8),0.15,1)", {"too_quiet": (8, 20)}),
    ("1", {}),
])
def test_finds_them_in_a_real_file(tmp_path, volume, expected):
    file = tmp_path / "a.mp4"
    # Pink noise is closer to real sound than a single tone.
    subprocess.run(
        ["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "testsrc2=s=160x90:r=30:d=20",
         "-f", "lavfi", "-i", "anoisesrc=c=pink:a=0.2:r=48000:d=20:seed=1",
         "-af", f"volume='{volume}':eval=frame,alimiter=limit=1:level=0,aformat=s16",
         "-c:v", "mpeg4", "-c:a", "aac", "-b:a", "192k", str(file)], check=True)
    found = {finding.kind: (finding.section.start, finding.section.end)
             for finding in check_loudness(scan_for_sound(read_media_info(file)))}
    assert found.keys() == expected.keys()
    for kind, times in expected.items():
        assert found[kind] == pytest.approx(times, abs=0.5)


def test_the_command_line_says_what_it_found(tmp_path, capsys):
    file = tmp_path / "a.mp4"
    subprocess.run(
        ["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "testsrc2=s=160x90:r=30:d=20",
         "-f", "lavfi", "-i", "anoisesrc=c=pink:a=0.2:r=48000:d=20:seed=1",
         "-af", "volume='if(gt(t,8),0.15,1)':eval=frame", "-c:v", "mpeg4",
         "-c:a", "aac", "-b:a", "192k", str(file)], check=True)
    assert main([str(file), "--scan"]) == 1
    assert f"\n{NAME}\n  REVIEW" in capsys.readouterr().out


def test_a_video_with_nothing_to_measure_is_left_alone():
    # FFmpeg can give an average for sound that is too quiet to measure in parts.
    nothing = scan((-90.0, 10))
    assert kinds(nothing) == []
    assert kinds(scan()) == []  # too short for any parts at all
