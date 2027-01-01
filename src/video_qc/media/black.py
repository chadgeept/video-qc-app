"""Asks FFmpeg which frames of a video are black, and whether it has black bars."""

from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from video_qc.core.findings import Section
from video_qc.media.edges import SCALE, Edges, find_edges
from video_qc.media.fades import HEIGHT, WIDTH, is_fade
from video_qc.media.ffmpeg import MICROSECONDS, MediaError, analyse

# How dark a pixel must be to count as black: 0 is pure black, 1 is white.
# FFmpeg's own default is 0.10, which also catches dim scenes.
PIXEL_THRESHOLD = 0.05

# How much of the picture must be that dark. We measure at three levels.
FULLY = 0.98
MOSTLY = 0.80  # leaves room for a caption or logo on top of the black
HALF = 0.50  # tells a sudden flash from a scene that is dark anyway

# Black this short is more likely to be a gap than a planned fade.
FLASH_FRAMES = 5


@dataclass(frozen=True)
class BlackScan:
    frame_count: int
    fully: tuple[Section, ...]
    mostly: tuple[Section, ...] = ()
    half: tuple[Section, ...] = ()
    had_errors: bool = False  # FFmpeg had trouble reading part of the video
    # These are found here too, so that the video is only read once.
    edges: Edges | None = None
    fades: tuple[Section, ...] = ()  # short black that the picture fades into and out of
    length: float = 0.0  # seconds, up to the end of the last frame
    longest_frame: float = 0.0  # seconds that one frame stayed, not counting the last


def scan_for_black(
    path: Path,
    on_progress: Callable[[float], None] = lambda seconds: None,
    should_stop: Callable[[], bool] = lambda: False,
) -> BlackScan:
    """Look at every frame once. The file is never changed.

    About twice a second, on_progress is told how many seconds of video are done,
    and should_stop is asked whether to give up.
    """
    path = Path(path).absolute()
    levels = (FULLY, MOSTLY, HALF)
    # Count time in microseconds, from the first frame.
    filters = ["settb=AVTB", "setpts=PTS-STARTPTS"]
    for number, level in enumerate(levels):
        filters += [
            f"blackdetect=d=0:pix_th={PIXEL_THRESHOLD}:pic_th={level}",
            # Label every frame, so that every frame gets listed.
            "metadata=mode=add:key=video_qc:value=1",
            f"metadata=mode=print:file=level{number}.txt",
            # Clear the labels, ready for the next level.
            "metadata=mode=delete",
        ]
    arguments = [
        # The brightest that each pixel ever gets, looking twice a second.
        "-map", "0:V:0", "-vf",
        f"fps=2,scale=trunc(iw/{SCALE}):trunc(ih/{SCALE}):flags=area,format=gray,"
        "lagfun=decay=1",
        "-f", "image2", "-update", "1", "brightest.pgm",
        # A tiny picture of every frame.
        "-map", "0:V:0", "-vf", f"scale={WIDTH}:{HEIGHT}:flags=area,format=gray",
        "-fps_mode", "passthrough", "-f", "rawvideo", "pictures.gray",
        "-map", "0:V:0", "-vf", ",".join(filters),
    ]
    with analyse(path, arguments, on_progress, should_stop) as (folder, had_errors):
        found = []
        for number in range(len(levels)):
            with open(Path(folder, f"level{number}.txt"), encoding="utf-8") as lines:
                found.append(_parse(lines))
        edges = find_edges(Path(folder, "brightest.pgm"))
        fades = tuple(
            section for section in found[0][0]
            if section.frames <= FLASH_FRAMES
            and is_fade(section, Path(folder, "pictures.gray")))

    fully, mostly, half = (tuple(sections) for sections, *_ in found)
    _, frame_count, length, longest = found[0]
    if frame_count == 0:
        raise MediaError(f"Could not scan {path.name}. It may be damaged.")
    return BlackScan(frame_count, fully, mostly, half, had_errors, edges, fades, length,
                     longest)


def _parse(lines) -> tuple[list[Section], int, float, float]:
    """Read FFmpeg's list, which has a "frame:" line and then its labels."""
    sections = []
    count = 0
    time = previous = longest = 0.0
    start = None  # (frame number, seconds) of the black section we are in
    for line in lines:
        line = line.strip()
        if line.startswith("frame:"):
            previous, time = time, _seconds(line)
            longest = max(longest, time - previous)
            count += 1
        elif line.startswith("lavfi.black_start="):
            start = (count - 1, time)
        elif line.startswith("lavfi.black_end=") and start:
            sections.append(Section(start[0], count - 1, start[1], time))
            start = None
    end = time + (time - previous)  # add the length of the last frame
    if start:  # still black when the video ended
        sections.append(Section(start[0], count, start[1], end))
    return sections, count, end, longest


def _seconds(line: str) -> float:
    """Read the time from "frame:12   pts:500500   pts_time:0.5005"."""
    for part in line.split():
        if part.startswith("pts:"):
            return int(part.removeprefix("pts:")) / MICROSECONDS
    raise MediaError("FFmpeg gave a frame with no time.")
