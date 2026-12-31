"""Tests for finding places with no sound."""

import subprocess

import pytest

from video_qc.checks.silence import check_silence
from video_qc.core.findings import Outcome, Section
from video_qc.media.ffmpeg import Cancelled
from video_qc.media.probe import read_media_info
from video_qc.media.sound import SoundScan, scan_for_sound
from video_qc.scan import check_video


def make_clip(path, sound, *options):
    """Make 8 seconds of video. Options go just before the sound."""
    subprocess.run(
        ["ffmpeg", "-v", "error", "-y",
         "-f", "lavfi", "-i", "testsrc2=s=160x90:r=30:d=8",
         *options, "-f", "lavfi", "-i", sound,
         "-c:v", "mpeg4", "-c:a", "pcm_s16le" if path.suffix == ".mov" else "aac",
         str(path)], check=True)
    return read_media_info(path)


def found(info):
    """The kind, start and end of everything the check reports."""
    return [(f.kind, round(f.section.start, 1), round(f.section.end, 1))
            for f in check_silence(scan_for_sound(info))]


@pytest.mark.parametrize("name", ["a.mp4", "a.mov"])
def test_finds_sound_that_drops_out(tmp_path, name):
    info = make_clip(tmp_path / name, "sine=d=8,volume=0:enable='between(t,3,5)'")
    assert found(info) == [("silence", 3.0, 5.0)]
    [finding] = check_silence(scan_for_sound(info))
    assert finding.outcome is Outcome.REVIEW
    assert finding.section.start_frame in (90, 91)


def test_steady_sound_has_no_findings(tmp_path):
    assert found(make_clip(tmp_path / "a.mp4", "sine=d=8")) == []


def test_a_quiet_room_is_not_silence(tmp_path):
    room = "anoisesrc=d=8:c=pink:a=1:seed=1,volume=-56dB"
    assert found(make_clip(tmp_path / "a.mp4", room)) == []


def test_a_short_pause_is_not_reported(tmp_path):
    pause = "sine=d=8,volume=0:enable='between(t,3,3.7)'"
    assert found(make_clip(tmp_path / "a.mp4", pause)) == []


def test_a_silent_track_is_reported(tmp_path):
    info = make_clip(tmp_path / "a.mp4", "anullsrc=d=8")
    assert found(info) == [("all_silent", 0.0, 8.0)]


def test_sound_that_stops_early_or_starts_late(tmp_path):
    # Here the file has no sound at all for part of the video, instead of silence.
    early = make_clip(tmp_path / "early.mp4", "sine=d=5")
    assert found(early) == [("silent_at_end", 5.0, 8.0)]
    late = make_clip(tmp_path / "late.mp4", "sine=d=5", "-itsoffset", "3")
    assert found(late) == [("silent_at_start", 0.0, 3.0)]


def test_a_video_with_no_sound_track(tmp_path):
    clip = tmp_path / "a.mp4"
    subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i",
                    "testsrc2=s=160x90:r=30:d=1", "-c:v", "mpeg4", str(clip)],
                   check=True)
    [finding] = check_silence(scan_for_sound(read_media_info(clip)))
    assert (finding.kind, finding.outcome) == ("no_sound", Outcome.REVIEW)


def test_healthy_sound_has_no_errors_and_reports_progress(tmp_path):
    seen = []
    scan = scan_for_sound(make_clip(tmp_path / "a.mp4", "sine=d=8"), seen.append)
    assert not scan.had_errors
    assert seen[-1] == pytest.approx(8, abs=0.1)


def test_can_be_cancelled(tmp_path):
    info = make_clip(tmp_path / "a.mp4", "sine=d=8")
    with pytest.raises(Cancelled):
        scan_for_sound(info, should_stop=lambda: True)


@pytest.mark.parametrize("start, end, expected", [
    (0, 4, Outcome.PASS), (0, 6, Outcome.REVIEW),
    (56, 60, Outcome.PASS), (30, 60, Outcome.REVIEW),
])
def test_only_long_silence_at_the_start_or_end_needs_a_look(start, end, expected):
    section = Section(start * 30, end * 30, float(start), float(end))
    [finding] = check_silence(SoundScan(60.0, silent=(section,)))
    assert finding.outcome is expected


def test_times_land_on_a_frame(tmp_path):
    # Or the list could say 0:01 for a problem at 00:00:02:00 in the editor.
    clip = make_clip(tmp_path / "a.mp4", "sine=d=8,volume=0:enable='between(t,1.99,4.2)'")
    [finding] = [f for f in check_video(clip.path).findings if f.kind == "silence"]
    assert (finding.section.start_frame, finding.section.start) == (60, 2.0)
