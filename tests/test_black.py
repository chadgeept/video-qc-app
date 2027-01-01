"""Tests for finding black frames."""

import subprocess
from fractions import Fraction

import pytest

from video_qc.checks.black import check_black
from video_qc.cli import main
from video_qc.core.findings import Outcome, Section
from video_qc.core.timecode import timecode
from video_qc.media.black import BlackScan, scan_for_black
from video_qc.media.fades import brightens_smoothly
from video_qc.media.ffmpeg import Cancelled


CAPTION = "drawbox=x=40:y=130:w=240:h=30:c=white:t=fill,"  # an eighth of the picture


def make_clip(path, black="", color="testsrc2=s=320x180", codec="mpeg4",
              rate="24000/1001", overlay="", sound=False):
    """Make 48 frames, painting black over those that match the condition."""
    paint = f"drawbox=c=black:t=fill:enable='{black}'," if black else ""
    paint += overlay
    subprocess.run(
        ["ffmpeg", "-v", "error", "-y", "-f", "lavfi",
         "-i", f"{color}:r={rate}",
         *(["-f", "lavfi", "-i", "sine=d=2.002"] if sound else []), "-vf", f"{paint}format=yuv420p" if codec == "mpeg4"
         else f"{paint}format=yuv422p10le",
         "-frames:v", "48", "-c:v", codec, "-q:v", "2", str(path)],
        check=True,
    )
    return path


def section(start, end):
    return Section(start, end, start / 24, end / 24)


def frames(scan):
    return [(s.start_frame, s.end_frame) for s in scan.fully]


@pytest.mark.parametrize("codec, name", [("mpeg4", "a.mp4"), ("prores_ks", "a.mov")])
def test_finds_a_single_black_frame(tmp_path, codec, name):
    scan = scan_for_black(make_clip(tmp_path / name, "eq(n,30)", codec=codec))
    assert frames(scan) == [(30, 31)]
    assert scan.frame_count == 48
    assert scan.fully[0].start == pytest.approx(30 * 1001 / 24000, abs=0.001)
    assert not scan.had_errors


def test_finds_start_middle_and_end(tmp_path):
    clip = make_clip(tmp_path / "a.mp4", "lt(n,5)+between(n,20,22)+gte(n,40)")
    scan = scan_for_black(clip)
    assert frames(scan) == [(0, 5), (20, 23), (40, 48)]
    assert scan.fully[-1].end == pytest.approx(48 * 1001 / 24000, abs=0.001)
    assert [f.outcome for f in check_black(scan)] == [
        Outcome.REVIEW, Outcome.PASS, Outcome.PASS]


def test_one_black_frame_at_the_very_end(tmp_path):
    scan = scan_for_black(make_clip(tmp_path / "a.mp4", "eq(n,47)"))
    assert frames(scan) == [(47, 48)]


def test_normal_and_dim_pictures_are_not_black(tmp_path):
    assert not scan_for_black(make_clip(tmp_path / "normal.mp4")).fully
    dim = make_clip(tmp_path / "dim.mp4", color="color=c=0x141414:s=320x180")
    assert not scan_for_black(dim).fully


def test_all_black_needs_review():
    scan = BlackScan(48, fully=(section(0, 48),))
    assert [f.outcome for f in check_black(scan)] == [Outcome.REVIEW]


def test_short_black_is_a_likely_gap_and_long_black_a_possible_fade():
    scan = BlackScan(200, fully=(section(20, 60), section(100, 105), section(150, 156)))
    found = [(f.section.start_frame, f.message) for f in check_black(scan)]
    # The likely gap is listed first, even though it comes later in the video.
    assert found == [
        (100, "flash of black, likely a gap between clips"),
        (20, "black mid-video, possibly a planned fade"),
        (150, "black mid-video, possibly a planned fade"),
    ]


def fade_clip(path, out, back):
    """Black from frame 30 to 32. The picture takes this many frames to get there."""
    down = f"clip((30-N)/{out},0,1)"
    up = f"clip((N-32)/{back},0,1)"
    subprocess.run(
        ["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "testsrc2=s=320x180:r=24",
         "-vf", f"format=gray,geq=lum='lum(X,Y)*if(lt(N,31),{down},{up})',"
         "format=yuv420p",
         "-frames:v", "64", "-c:v", "mpeg4", "-q:v", "2", str(path)], check=True)
    return path


@pytest.mark.parametrize("out, back, kind", [
    (12, 12, "black_fade"),
    (8, 16, "black_fade"),
    (1, 1, "gap"),
    (12, 1, "gap"),  # fades out, then the next clip cuts in
    (1, 12, "gap"),
])
def test_only_black_with_a_fade_on_both_sides_is_planned(tmp_path, out, back, kind):
    (finding,) = check_black(scan_for_black(fade_clip(tmp_path / "a.mp4", out, back)))
    assert finding.kind == kind
    assert finding.outcome is (Outcome.PASS if kind == "black_fade" else Outcome.REVIEW)


@pytest.mark.parametrize("levels, smooth", [
    # Both measured in real videos, where the fades were on purpose.
    ((6, 15, 28, 43, 57, 72, 86, 101, 115, 129, 129), True),
    ((6, 7, 7, 8, 9, 10, 11, 12, 14, 15, 17, 19, 21), True),
    ((4, 128, 128, 128, 128, 128), False),
    ((4, 40, 47, 54, 61, 68, 75, 82, 89, 96, 103, 110, 117, 124), False),  # then sunrise
    ((4, 9, 9, 9, 9, 9), False),  # a cut to a dark scene
    ((4, 6, 8, 10, 12, 100, 100), False),  # begins to fade, then cuts
    ((4, 6, 5, 6), False),
    ((4,), False),
])
def test_a_fade_has_no_sudden_step(levels, smooth):
    assert brightens_smoothly(levels) is smooth


def test_gap_behind_a_caption_is_found(tmp_path):
    scan = scan_for_black(make_clip(
        tmp_path / "a.mp4", "between(n,20,21)", overlay=CAPTION))
    assert scan.fully == ()
    (finding,) = check_black(scan)
    assert (finding.section.start_frame, finding.section.end_frame) == (20, 22)
    assert finding.outcome is Outcome.REVIEW
    assert "behind a caption or logo" in finding.message


def test_a_gap_is_reported_only_once():
    scan = BlackScan(100, fully=(section(20, 22),), mostly=(section(20, 23),),
                     half=(section(19, 23),))
    assert len(check_black(scan)) == 1


def test_dark_scene_is_not_a_gap():
    # The scene stays at least half black, and drifts past 80% for a moment.
    scan = BlackScan(100, fully=(), mostly=(section(40, 42), section(50, 51)),
                     half=(section(10, 90),))
    assert check_black(scan) == []


def test_long_black_with_a_title_is_not_a_gap(tmp_path):
    scan = scan_for_black(make_clip(
        tmp_path / "a.mp4", "between(n,10,35)", overlay=CAPTION))
    assert check_black(scan) == []


def test_a_single_black_frame_is_all_black(tmp_path):
    clip = tmp_path / "a.mp4"
    subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "color=black:s=320x180",
                    "-frames:v", "1", "-c:v", "mpeg4", str(clip)], check=True)
    [finding] = check_black(scan_for_black(clip))
    assert finding.kind == "all_black"


def test_reading_trouble_never_passes():
    findings = check_black(BlackScan(48, fully=(), had_errors=True))
    assert [f.outcome for f in findings] == [Outcome.REVIEW]


def test_damaged_picture_data_is_noticed(tmp_path):
    clip = make_clip(tmp_path / "a.mp4")
    data = bytearray(clip.read_bytes())
    middle = len(data) // 2
    data[middle:middle + 3000] = b"\xff" * 3000
    clip.write_bytes(data)
    assert scan_for_black(clip).had_errors


def test_half_copied_file_is_noticed(tmp_path):
    # Web-ready files keep their index at the front, so the specs of one that was
    # cut short still look normal. Only the scan can tell.
    whole = make_clip(tmp_path / "whole.mp4")
    ready = tmp_path / "ready.mp4"
    subprocess.run(["ffmpeg", "-v", "error", "-i", str(whole), "-c", "copy",
                    "-movflags", "+faststart", str(ready)], check=True)
    data = ready.read_bytes()
    ready.write_bytes(data[: len(data) // 2])
    assert scan_for_black(ready).had_errors


def test_scan_reports_progress(tmp_path):
    seen = []
    scan_for_black(make_clip(tmp_path / "a.mp4"), on_progress=seen.append)
    assert seen[-1] == pytest.approx(2, abs=0.1)


def test_scan_can_be_cancelled(tmp_path):
    with pytest.raises(Cancelled):
        scan_for_black(make_clip(tmp_path / "a.mp4"), should_stop=lambda: True)


def test_command_line_scan(tmp_path, capsys):
    clip = make_clip(tmp_path / "a.mp4", "eq(n,30)", sound=True)
    assert main([str(clip), "--scan", "--fps", "23.976"]) == 1
    output = capsys.readouterr().out
    assert "REVIEW  00:00:01:06  1 frame (0.04 s)  flash of black" in output
    assert "likely a gap between clips" in output
    assert ("Result: REVIEW (checked: frame rate, black frames, "
            "black bars, ending, sound on one side, silence, loudness)") in output

    assert main([str(make_clip(tmp_path / "b.mp4", "lt(n,5)", sound=True)), "--scan"]) == 0
    output = capsys.readouterr().out
    assert "note    00:00:00:00  5 frames" in output
    assert ("Result: PASS (checked: black frames, black bars, ending, sound on one side, "
            "silence, loudness)") in output


@pytest.mark.parametrize("frame, rate, expected", [
    (30, Fraction(24000, 1001), "00:00:01:06"),
    (90000, Fraction(25), "01:00:00:00"),
    # Drop-frame: numbers 00 and 01 are skipped each minute, except every tenth.
    (1799, Fraction(30000, 1001), "00:00:59;29"),
    (1800, Fraction(30000, 1001), "00:01:00;02"),
    (17981, Fraction(30000, 1001), "00:09:59;29"),
    (17982, Fraction(30000, 1001), "00:10:00;00"),
    (107892, Fraction(30000, 1001), "01:00:00;00"),
    (3600, Fraction(60000, 1001), "00:01:00;04"),
])
def test_timecode(frame, rate, expected):
    assert timecode(frame, rate) == expected


def test_timecode_never_divides_by_nothing():
    # A slide show saved at one frame every four seconds.
    assert timecode(3, Fraction(1, 4)) == "00:00:03:00"
