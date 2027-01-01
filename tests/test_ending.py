"""Tests for a picture that stops before the sound, and for all the files where it doesn't."""

import hashlib
import subprocess
from fractions import Fraction
from pathlib import Path

import pytest

from video_qc.checks.ending import check_ending
from video_qc.cli import main
from video_qc.core.assignment import Assignment
from video_qc.core.findings import Outcome
from video_qc.core.specs import ExpectedSpecs, Measured, compare_specs
from video_qc.media.black import BlackScan
from video_qc.media.ffmpeg import MediaError
from video_qc.media.probe import MediaInfo, read_media_info
from video_qc.media.sound import SoundScan
from video_qc.scan import check_video
from video_qc.ui import wording

INFO = MediaInfo(Path("a.mkv"), 1920, 1080, Fraction(30), False, 20.0, "h264", None, ())
TITLE = "The picture ends before the sound"
LOSSLESS = {".mov": "pcm_s16le", ".webm": "libopus"}


def make_clip(path, picture, sound, *options, tone="sine=r=48000", rate="30"):
    """A moving picture and a tone, each with its own length in seconds."""
    subprocess.run(
        ["ffmpeg", "-v", "error", "-y",
         "-f", "lavfi", "-i", f"testsrc2=s=160x90:r={rate}:d={picture}",
         "-f", "lavfi", "-i", f"{tone},atrim=end={sound}", *options,
         "-c:v", "libvpx" if path.suffix == ".webm" else "mpeg4",
         "-c:a", LOSSLESS.get(path.suffix, "aac"), str(path)], check=True)
    return path


def kinds(path):
    return [finding.kind for finding in check_video(path).findings]


@pytest.mark.parametrize("name", ["a.mp4", "a.mov", "a.mkv", "a.ts", "a.webm"])
def test_finds_a_picture_that_stops_before_the_sound(tmp_path, name):
    report = check_video(make_clip(tmp_path / name, 3, 8))
    [finding] = report.findings
    assert (finding.kind, finding.outcome) == ("picture_ends_early", Outcome.REVIEW)
    assert finding.section.start == pytest.approx(3, abs=0.05)
    assert finding.section.end == pytest.approx(8, abs=0.05)
    [card] = wording.problems(report)
    assert (card.title, card.at, card.level) == (TITLE, "0:03", "fix")
    assert "The picture ends at 0:03, but the sound track goes on until 0:08." in card.why


def test_sound_that_is_left_over_but_silent_is_one_problem_and_not_two(tmp_path):
    tone = "sine=r=48000,volume=0:enable='gte(t,3)'"
    report = check_video(make_clip(tmp_path / "a.mp4", 3, 12, tone=tone))
    assert [finding.kind for finding in report.findings] == ["picture_ends_early"]


def test_a_long_silence_before_the_picture_ends_is_still_reported(tmp_path):
    tone = "sine=r=48000,volume=0:enable='gte(t,2)'"
    assert kinds(make_clip(tmp_path / "a.mp4", 8, 12, tone=tone)) == [
        "picture_ends_early", "silent_at_end"]


# Ordinary files. None of these may get a warning about the ending.

@pytest.mark.parametrize("name, rate, sound", [
    ("a.mp4", "24000/1001", "sine=r=44100"), ("a.mp4", "25", "sine=r=22050"),
    ("a.mp4", "10", "sine=r=8000"), ("a.mov", "30", "sine=r=48000"),
    ("a.mkv", "60", "sine=r=48000"), ("a.ts", "25", "sine=r=48000"),
    ("a.avi", "30", "sine=r=44100"), ("a.webm", "30", "sine=r=48000"),
])
def test_an_ordinary_export_is_fine(tmp_path, name, rate, sound):
    assert kinds(make_clip(tmp_path / name, 4, 4, rate=rate, tone=sound)) == []


@pytest.mark.parametrize("sound", [3.5, 3.9, 4.03, 4.1, 4.5, 4.9])
def test_sound_that_is_a_little_shorter_or_longer_is_fine(tmp_path, sound):
    assert kinds(make_clip(tmp_path / "a.mp4", 4, sound)) == []


def test_sound_that_ends_first_is_only_reported_as_silence(tmp_path):
    assert kinds(make_clip(tmp_path / "a.mp4", 10, 4)) == ["silent_at_end"]


def test_a_video_with_no_sound_is_only_told_that(tmp_path):
    assert kinds(make_clip(tmp_path / "a.mp4", 3, 3, "-an")) == ["no_sound"]


def test_a_file_with_only_sound_is_refused_as_before(tmp_path):
    song = tmp_path / "song.m4a"
    subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "sine=d=4", str(song)],
                   check=True)
    with pytest.raises(MediaError, match="has audio but no video"):
        check_video(song)


def test_cover_art_is_not_a_picture_that_ends(tmp_path):
    song = tmp_path / "song.mp3"
    subprocess.run(
        ["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "sine=d=4", "-f", "lavfi", "-i",
         "testsrc2=s=90x90:d=0.04", "-map", "0", "-map", "1", "-c:v", "mjpeg",
         "-disposition:v", "attached_pic", str(song)], check=True)
    with pytest.raises(MediaError, match="has audio but no video"):
        check_video(song)


def test_a_screen_recording_that_ends_on_a_still_picture_is_fine(tmp_path):
    # It has frames for 3 seconds, and nothing moves after that. The file says that the last
    # frame stays until 8 seconds.
    still = make_clip(tmp_path / "a.mp4", 8, 8, "-vf", "select='lt(t,3)+gte(t,7.96)'",
                      "-fps_mode", "vfr")
    assert read_media_info(still).may_be_variable
    assert kinds(still) == []
    held = make_clip(tmp_path / "b.mp4", 8, 8, "-vf", "select='lt(t,3)'", "-fps_mode", "vfr",
                     "-bsf:v", "setts=duration='if(eq(N,89),5/TB,DURATION)'")
    assert read_media_info(held).picture_ends == pytest.approx(8, abs=0.1)
    assert kinds(held) == []


def test_a_file_that_does_not_say_how_long_the_last_frame_stays(tmp_path):
    # Frames have stayed for 3 seconds before, so the last one may too.
    clip = make_clip(tmp_path / "a.mkv", 8, 8, "-vf", "select='lt(t,1)+between(t,4,5.5)'",
                     "-fps_mode", "vfr")
    assert kinds(clip) == []


def test_a_picture_that_starts_late_does_not_seem_to_end_early(tmp_path):
    clip = tmp_path / "late.mkv"  # an MP4 says where its picture ends
    subprocess.run(
        ["ffmpeg", "-v", "error", "-itsoffset", "3", "-f", "lavfi", "-i",
         "testsrc2=s=160x90:r=30:d=5", "-f", "lavfi", "-i", "sine=d=8", "-c:v", "mpeg4",
         str(clip)], check=True)
    assert "picture_ends_early" not in kinds(clip)


def test_exactly_a_second_is_the_limit():
    def found(sound_ends, **more):
        picture = BlackScan(240, (), length=8.0, **more)
        return check_ending(picture, SoundScan(20.0, ends=sound_ends), INFO)
    assert found(8.99) == found(None) == []
    assert found(9.0)
    assert found(9.0, longest_frame=2.0) == []


@pytest.mark.parametrize("sound_ends, shown", [
    (7.98, "0:08"),  # FFmpeg 7.1.1 made an 8-second test file end here
    (7.9999, "0:08"), (8.0, "0:08"), (8.02, "0:08"),
    (7.94, "0:07"), (7.5, "0:07"), (7.49, "0:07"),  # really shorter
])
def test_sound_that_stops_just_short_of_a_second_is_not_shown_as_the_one_before(
        sound_ends, shown):
    [card], [spec], details = all_the_words(3.0, sound_ends)
    assert card.at == "0:03"
    assert f"ends at 0:03, but the sound track goes on until {shown}." in card.why
    assert spec.actual == details["Length"] == f"0:03 of picture and {shown} of sound"


@pytest.mark.parametrize("picture_ends", [
    6.98, 6.994, 6.995, 6.996, 7.0, 7.004, 7.005, 7.006, 7.49, 7.5, 7.94, 7.95, 7.98])
def test_the_two_times_are_never_the_same(picture_ends):
    [card], [spec], _ = all_the_words(picture_ends, picture_ends + 1.0001)
    picture, sound = spec.actual.removesuffix(" of sound").split(" of picture and ")
    assert picture != sound
    assert card.at == picture
    assert f"ends at {picture}, but the sound track goes on until {sound}." in card.why


def all_the_words(picture_ends, sound_ends):
    """What the app says in each place, without needing a file that ends at that moment."""
    found = check_ending(BlackScan(90, (), length=picture_ends),
                         SoundScan(20.0, ends=sound_ends, frame_rate=Fraction(30)), INFO)
    [place] = [finding.section for finding in found]
    measured = Measured(uneven_end=(place.start, place.end))
    specs = compare_specs(INFO, ExpectedSpecs(longest=60), measured)
    return (wording.describe_all(found, INFO), [s for s in specs if s.name == "Length"],
            dict(wording.details(INFO, measured)))


# Assignments

def length(path, shortest, longest):
    rules = Assignment("Film", ExpectedSpecs(shortest=shortest, longest=longest))
    return check_video(path, assignment=rules)


@pytest.mark.parametrize("shortest, longest, outcome", [
    (7, 9, Outcome.REVIEW),  # only the sound fits
    (2, 4, Outcome.REVIEW),  # only the picture fits
    (2, 10, Outcome.REVIEW),
    (20, 30, Outcome.FAIL),
])
def test_an_assignment_never_says_that_the_length_matches(
        tmp_path, shortest, longest, outcome):
    report = length(make_clip(tmp_path / "a.mp4", 3, 8), shortest, longest)
    [spec] = report.specs
    assert (spec.outcome, spec.actual) == (outcome, "0:03 of picture and 0:08 of sound")
    assert report.met == []
    assert dict(wording.details(report.info, report.measured))["Length"] == spec.actual
    assert [card.title for card in wording.problems(report)][1:] == [TITLE]


def test_an_ordinary_length_still_matches(tmp_path):
    [spec] = length(make_clip(tmp_path / "a.mp4", 4, 4.5), 3, 5).specs
    assert (spec.outcome, spec.actual) == (Outcome.PASS, "0:04")


def test_the_command_line_says_it_too(tmp_path, capsys):
    clip = make_clip(tmp_path / "a.mp4", 3, 8)
    assert main([str(clip), "--scan"]) == 1
    assert "the picture ends before the sound" in capsys.readouterr().out


def test_the_video_is_not_changed(tmp_path):
    clip = Path(make_clip(tmp_path / "a.mp4", 3, 8))
    before = hashlib.sha256(clip.read_bytes()).digest(), clip.stat().st_mtime_ns
    check_video(clip)
    assert (hashlib.sha256(clip.read_bytes()).digest(), clip.stat().st_mtime_ns) == before
    assert list(tmp_path.iterdir()) == [clip]
