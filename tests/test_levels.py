"""Tests for measuring loudness and peaks, and for asking for them."""

import re
import subprocess

import pytest

from video_qc.core.assignment import Assignment
from video_qc.core.findings import Outcome
from video_qc.core.specs import ExpectedSpecs
from video_qc.media.probe import read_media_info
from video_qc.media.sound import scan_for_sound
from video_qc.scan import check_video


def make(path, sound="sine=f=1000:d=4,volume=-3dB", layout="stereo", seconds=4):
    audio = ["-f", "lavfi", "-i", f"{sound},aformat=channel_layouts={layout}",
             "-c:a", "pcm_s16le"] if sound else []
    subprocess.run(
        ["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i",
         f"testsrc2=s=320x180:r=24:d={seconds}", *audio, "-c:v", "mpeg4", str(path)],
        check=True)
    return path


def unmet(path, **expected):
    report = check_video(path, assignment=Assignment("A", ExpectedSpecs(**expected)))
    return {result.name: (result.outcome, result.actual) for result in report.unmet}


def test_gives_the_same_numbers_as_ffmpeg(tmp_path):
    video = make(tmp_path / "a.mov")
    scan = scan_for_sound(read_media_info(video))
    summary = subprocess.run(
        ["ffmpeg", "-nostdin", "-i", str(video), "-af", "ebur128=peak=true:framelog=quiet",
         "-f", "null", "-"], capture_output=True, text=True, check=True).stderr
    average = float(re.search(r"I:\s+(-?[\d.]+) LUFS", summary)[1])
    peak = float(re.search(r"Peak:\s+(-?[\d.]+) dBFS", summary)[1])
    assert scan.average == pytest.approx(average, abs=0.1)
    assert scan.highest == pytest.approx(peak, abs=0.1)


def test_mono_counts_the_same_as_when_it_plays_from_both_sides(tmp_path):
    both, one = (scan_for_sound(read_media_info(make(
        tmp_path / f"{layout}.mov", "sine=f=1000:d=4,volume=-3dB,pan=" + pan, layout)))
        for layout, pan in (("stereo", "stereo|c0=c0|c1=c0"), ("mono", "mono|c0=c0")))
    assert one.average == pytest.approx(both.average, abs=0.1)


def test_a_peak_between_samples_is_noticed(tmp_path):
    # A quarter of the sampling rate, shifted so that no sample lands on the top.
    wave = "aevalsrc='0.99*sin(2*PI*12000*t+PI/4)/0.7072':s=48000:d=4"
    video = make(tmp_path / "a.mov", wave)
    scan = scan_for_sound(read_media_info(video))
    assert scan.highest > max(scan.peaks) + 2.5
    assert unmet(video, highest_peak=-1)["Highest peak"][0] is Outcome.FAIL


def test_only_judged_when_the_assignment_asks(tmp_path):
    video = make(tmp_path / "a.mov")
    level = scan_for_sound(read_media_info(video)).average
    assert not check_video(video).to_review
    assert unmet(video, loudness=(level - 1, level + 1), highest_peak=0, channels=2) == {}
    wrong = unmet(video, loudness=(level + 2, level + 4), highest_peak=-60, channels=1)
    assert {name: outcome for name, (outcome, _) in wrong.items()} == {
        "Loudness": Outcome.FAIL, "Highest peak": Outcome.FAIL, "Channels": Outcome.FAIL}
    assert wrong["Channels"][1] == "stereo"


def test_missing_sound_is_only_reported_once(tmp_path):
    video = make(tmp_path / "a.mov", sound="")
    assert list(unmet(video, needs_sound=True, channels=2, loudness=(-16, -12))) == ["Sound"]
    assert unmet(video, channels=2)["Channels"] == (Outcome.FAIL, "no sound")
    assert unmet(video, loudness=(-16, -12))["Loudness"] == (Outcome.REVIEW, "no sound")


def test_a_very_quiet_video_is_only_reported_once(tmp_path):
    video = make(tmp_path / "a.mov", "sine=f=1000:d=4,volume=-30dB")
    assert [f.kind for f in check_video(video).to_review] == ["all_quiet"]
    report = check_video(video, assignment=Assignment(
        "A", ExpectedSpecs(loudness=(-16, -12))))
    assert [r.name for r in report.unmet] == ["Loudness"] and not report.to_review


@pytest.mark.parametrize("rate", [32000, 44100, 48000])
def test_readings_keep_time_at_every_sample_rate(tmp_path, rate):
    # Phones and music often use 44100. Counting that as 48000 made each second too
    # long, so a problem five minutes in was reported about 25 seconds early.
    clip = tmp_path / "a.mp4"
    subprocess.run(
        ["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "testsrc2=s=160x90:r=30:d=24",
         "-f", "lavfi", "-i", f"sine=r={rate}:d=24,aformat=channel_layouts=stereo",
         "-c:v", "mpeg4", "-c:a", "aac", str(clip)], check=True)
    scan = scan_for_sound(read_media_info(clip))
    assert len(scan.sides) == pytest.approx(24, abs=1)
    assert len(scan.loudness) == pytest.approx(240, abs=2)
    assert len(scan.peaks) == pytest.approx(240, abs=2)
