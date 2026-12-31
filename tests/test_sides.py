"""Tests for finding sound that comes from only one side."""

import subprocess

import pytest

from video_qc.checks.sides import check_sides
from video_qc.checks.silence import check_silence
from video_qc.core.findings import Outcome
from video_qc.media.probe import read_media_info
from video_qc.media.sound import SoundScan, scan_for_sound

VOICE = "sine=d=8:f=440,volume=5dB"


def scan(path, left, right):
    """Make 8 seconds of stereo from two sounds, and listen to it."""
    subprocess.run(
        ["ffmpeg", "-v", "error", "-y",
         "-f", "lavfi", "-i", "testsrc2=s=160x90:r=30:d=8",
         "-f", "lavfi", "-i", left, "-f", "lavfi", "-i", right,
         "-filter_complex",
         "[1]aformat=sample_rates=48000:channel_layouts=mono[l];"
         "[2]aformat=sample_rates=48000:channel_layouts=mono[r];"
         "[l][r]join=inputs=2:channel_layout=stereo[a]",
         "-map", "0:v", "-map", "[a]", "-c:v", "mpeg4", "-c:a", "aac", str(path)],
        check=True)
    return scan_for_sound(read_media_info(path))


def found(sound):
    return [(f.kind, round(f.section.start, 1), round(f.section.end, 1))
            for f in check_sides(sound)]


def silent(start, end):
    return f",volume=0:enable='between(t,{start},{end})'"


def test_finds_a_part_with_one_side_missing(tmp_path):
    clip = tmp_path / "a.mp4"
    assert found(scan(clip, VOICE, VOICE + silent(3, 6))) == [("only_left", 3.0, 6.0)]
    assert found(scan(clip, VOICE + silent(3, 6), VOICE)) == [("only_right", 3.0, 6.0)]


def test_an_unused_input_that_hisses_still_counts_as_missing(tmp_path):
    hiss = "anoisesrc=d=8:c=white:a=1:seed=2,volume=-55dB"
    [(kind, *_)] = found(scan(tmp_path / "a.mp4", hiss, VOICE))
    assert kind == "all_right"


def test_a_short_part_is_found_even_when_the_missing_side_hisses(tmp_path):
    # The peaks of this hiss are too loud to count as quiet.
    hiss = "anoisesrc=d=8:c=white:a=1:seed=2,volume=-45dB"
    other = f"[2]{silent(2, 6)[1:]}[cut];{hiss}[hiss];[cut][hiss]amix=normalize=0,"
    clip = tmp_path / "a.mp4"
    subprocess.run(
        ["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "testsrc2=s=160x90:r=30:d=8",
         "-f", "lavfi", "-i", VOICE, "-f", "lavfi", "-i", VOICE, "-filter_complex",
         f"[1]aformat=sample_rates=48000[l];{other}aformat=sample_rates=48000[r];"
         "[l][r]join=inputs=2:channel_layout=stereo[a]",
         "-map", "0:v", "-map", "[a]", "-c:v", "mpeg4", "-c:a", "aac", str(clip)],
        check=True)
    sound = scan_for_sound(read_media_info(clip))
    assert sound.right_quiet == ()
    [(kind, start, end)] = found(sound)
    assert kind == "only_left"
    assert 2 <= start <= 3 and end == 6  # it is found by whole seconds


def test_pauses_do_not_split_one_problem_into_many(tmp_path):
    left = VOICE + silent(2, 3.5) + silent(5, 6.5)
    sound = scan(tmp_path / "a.mp4", left, "anullsrc=d=8")
    assert found(sound) == [("all_left", 0.0, 8.0)]


def test_silence_on_both_sides_is_not_one_sided(tmp_path):
    both = VOICE + silent(3, 6)
    sound = scan(tmp_path / "a.mp4", both, both)
    assert found(sound) == []
    assert [f.kind for f in check_silence(sound)] == ["silence"]


@pytest.mark.parametrize("right", [
    "sine=d=8:f=440,volume=-15dB",  # leans to the left
    "sine=d=8:f=660",  # different on each side, as music is
    VOICE + silent(3, 3.7),  # a very short drop
])
def test_ordinary_stereo_is_not_reported(tmp_path, right):
    assert found(scan(tmp_path / "a.mp4", VOICE, right)) == []


def test_a_quiet_room_is_not_reported(tmp_path):
    # The two sides sit close to the limit, and one is a little louder.
    left = "anoisesrc=d=8:c=pink:a=1:seed=1,volume=-40dB"
    right = "anoisesrc=d=8:c=pink:a=1:seed=2,volume=-47dB"
    assert found(scan(tmp_path / "a.mp4", left, right)) == []


def test_mono_is_not_one_sided(tmp_path):
    # One channel plays through both speakers.
    clip = tmp_path / "a.mp4"
    subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i",
                    "testsrc2=s=160x90:r=30:d=2", "-f", "lavfi", "-i", "sine=d=2",
                    "-c:v", "mpeg4", "-c:a", "aac", "-ac", "1", str(clip)], check=True)
    assert found(scan_for_sound(read_media_info(clip))) == []


def lopsided(*seconds):
    return check_sides(SoundScan(float(len(seconds)), sides=seconds))


def test_finds_a_part_that_is_much_louder_on_one_side(tmp_path):
    level, down = (-20.0, -20.0), (-34.0, -20.0)
    [finding] = lopsided(*[level] * 15, *[down] * 12, *[level] * 15)
    assert finding.kind == "louder_right"
    assert (finding.section.start, finding.section.end) == (15, 27)
    [finding] = lopsided(*[(-20.0, -34.0)] * 30)
    assert finding.kind == "louder_left"


def test_normal_stereo_is_not_lopsided():
    assert lopsided(*[(-20.0, -26.0)] * 30) == []
    # Something loud that passes by on one side.
    assert lopsided(*[(-20.0, -20.0)] * 12, *[(-15.0, -35.0)] * 3,
                    *[(-20.0, -20.0)] * 12) == []
    assert lopsided(*[(-50.0, -80.0)] * 30) == []  # nearly nothing to hear
    assert lopsided(*[(float("-inf"), float("-inf"))] * 30) == []


TALK, PAUSE, BOTH = (-25.0, -52.0), (-51.0, -52.0), (-25.0, -26.0)


def spans(*seconds):
    return [(f.kind, f.section.start, f.section.end) for f in lopsided(*seconds)]


def test_a_missing_side_that_hisses():
    assert spans(*[BOTH] * 5, *[TALK] * 2, *[BOTH] * 5) == [("only_left", 5, 7)]
    assert spans(*[BOTH] * 5, *[TALK] * 1, *[BOTH] * 5) == []  # one sound effect
    assert spans(*[TALK[::-1]] * 8) == [("all_right", 0, 8)]
    # Short pauses belong to the same problem, and long ones do not.
    assert spans(*[BOTH] * 3, *[TALK] * 2, *[PAUSE] * 5, *[TALK] * 2, *[BOTH] * 3) == [
        ("only_left", 3, 12)]
    assert spans(*[BOTH] * 3, *[TALK] * 2, *[PAUSE] * 6, *[TALK] * 2, *[BOTH] * 3) == [
        ("only_left", 3, 5), ("only_left", 11, 13)]
    # Two effects with normal sound in between are not one problem.
    assert spans(*[BOTH] * 3, TALK, BOTH, TALK, *[BOTH] * 3) == []


def test_a_side_that_is_only_lower_is_not_missing():
    for quieter in ((-20.0, -38.0), (-25.0, -39.0), (-30.0, -44.0), (-46.0, -70.0)):
        assert spans(*[BOTH] * 5, *[quieter] * 4, *[BOTH] * 5) == []


def test_a_short_missing_part_does_not_hide_a_long_lopsided_one():
    down = (-25.0, -38.0)
    assert spans(*[down] * 14, *[TALK] * 3, *[down] * 14) == [
        ("louder_left", 0, 31), ("only_left", 14, 17)]


def test_surround_sound_says_that_the_sides_were_not_compared(tmp_path):
    clip = tmp_path / "a.mp4"
    subprocess.run(
        ["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "testsrc2=s=160x90:r=30:d=2",
         "-f", "lavfi", "-i", "sine=d=2,pan=5.1|FL=c0", "-c:v", "mpeg4", "-c:a", "aac",
         str(clip)], check=True)
    [finding] = check_sides(scan_for_sound(read_media_info(clip)))
    assert (finding.kind, finding.outcome) == ("surround", Outcome.PASS)


def test_a_missing_side_is_not_also_called_lopsided(tmp_path):
    long = VOICE.replace("d=8", "d=12")
    subprocess.run(
        ["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "testsrc2=s=160x90:r=30:d=12",
         "-f", "lavfi", "-i", f"{long},pan=stereo|c0=c0|c1=0*c0", "-c:v", "mpeg4",
         str(tmp_path / "a.mp4")], check=True)
    sound = scan_for_sound(read_media_info(tmp_path / "a.mp4"))
    assert [f.kind for f in check_sides(sound)] == ["all_left"]
