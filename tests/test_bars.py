"""Tests for finding black bars, and for the shape of the picture."""

import subprocess
from fractions import Fraction
from pathlib import Path

import pytest

from video_qc.checks.bars import check_bars
from video_qc.core.findings import Outcome
from video_qc.core.assignment import Assignment
from video_qc.core.specs import ExpectedSpecs
from video_qc.core.units import format_shape
from video_qc.media.black import scan_for_black
from video_qc.media.edges import Edges
from video_qc.media.probe import MediaInfo, read_media_info
from video_qc.scan import check_video


def make(path, change="null", source="testsrc2=s=640x360:r=24:d=2", more=()):
    subprocess.run(
        ["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", source, "-vf",
         f"{change},format=yuv420p", "-c:v", "mpeg4", "-q:v", "4", *more, str(path)],
        check=True)
    return path


def kinds(path):
    return [finding.kind for finding in
            check_bars(scan_for_black(path).edges, read_media_info(path))]


WIDE = "scale=640:270,pad=640:360:0:45"


@pytest.mark.parametrize("change, expected", [
    ("null", []),
    (WIDE, ["bars_top"]),
    ("scale=200:360,pad=640:360:220:0", ["bars_sides"]),
    ("scale=480:270,pad=640:360:80:45", ["border"]),
    ("scale=640:270,pad=640:360:0:20", ["uneven_bars"]),
    ("scale=640:320,pad=640:360:0:0", ["uneven_bars"]),
    ("scale=640:356,pad=640:360:0:0", []),  # too thin to matter
])
def test_tells_the_kinds_of_bars_apart(change, expected, tmp_path):
    assert kinds(make(tmp_path / "a.mp4", change)) == expected


def test_captions_inside_a_bar_do_not_hide_it(tmp_path):
    caption = "drawbox=x=220:y=325:w=200:h=16:t=fill:c=white"
    assert kinds(make(tmp_path / "a.mp4", f"{WIDE},{caption}")) == ["bars_top"]


def test_bars_for_part_of_the_video_are_left_alone(tmp_path):
    part = "drawbox=y={}:h=45:t=fill:c=black:enable='lt(t,1)'"
    both = f"{part.format(0)},{part.format(315)}"
    assert kinds(make(tmp_path / "a.mp4", both)) == []


@pytest.mark.parametrize("change", [
    "drawbox=t=fill:c=black",  # nothing to see
    # Words on a black screen, and something round with a soft edge.
    "drawbox=t=fill:c=black,drawbox=x=200:y=150:w=240:h=9:t=fill:c=white,"
    "drawbox=x=260:y=180:w=120:h=9:t=fill:c=white",
    "geq=lum='max(16,200-hypot(X-320,Y-180))':cb=128:cr=128",
])
def test_a_black_background_is_not_called_bars(change, tmp_path):
    assert kinds(make(tmp_path / "a.mp4", change)) == []


def test_a_video_stored_on_its_side_is_judged_the_way_people_see_it():
    edges = Edges(top=0, bottom=0, left=200, right=200)
    [finding] = check_bars(edges, MediaInfo(
        Path("a.mp4"), 1080, 1920, None, False, None, "h264", None, (), sideways=True))
    assert finding.kind == "bars_top"


def test_an_assignment_can_ask_for_no_bars(tmp_path):
    rules = Assignment("Film", ExpectedSpecs(no_bars=True))
    report = check_video(make(tmp_path / "a.mp4", WIDE), assignment=rules)
    [result] = report.unmet
    assert (result.name, result.actual) == ("Black bars", "black bars at the top and bottom")
    assert not [f for f in report.findings if f.check == "Black bars"]  # already said
    assert check_video(make(tmp_path / "b.mp4"), assignment=rules).unmet == []
    dark = make(tmp_path / "c.mp4", "drawbox=t=fill:c=black")
    assert check_video(dark, assignment=rules).unmet[0].outcome is Outcome.REVIEW


@pytest.mark.parametrize("size, more, met", [
    ("640x360", (), True), ("1366x768", (), True), ("640x480", (), False),
    ("360x640", (), False), ("480x360", ("-aspect", "16:9"), True),
])
def test_an_assignment_can_ask_for_a_shape_at_any_size(size, more, met, tmp_path):
    video = make(tmp_path / "a.mp4", source=f"testsrc2=s={size}:r=24:d=1", more=more)
    report = check_video(
        video, assignment=Assignment("Film", ExpectedSpecs(shape=Fraction(16, 9))))
    assert (report.unmet == []) is met


def test_names_of_shapes():
    assert [format_shape(shape) for shape in (1920 / 1080, 1080 / 1920, 1, 2.4)] == [
        "16:9", "9:16", "1:1", "2.40:1"]
