"""The reader: asks ffprobe for a video's details.

This file never prints anything. It returns a MediaInfo, or raises a
MediaError with a message that is ready to show to a person.
"""

import json
import subprocess
from collections.abc import Callable
from dataclasses import dataclass
from fractions import Fraction
from pathlib import Path

from video_qc.media.ffmpeg import MediaError, start, stoppable

# Rates further apart than this are treated as different. It must stay below
# 0.001, which is the gap between 23.976 and 24.
RATE_TOLERANCE = 0.0005


@dataclass(frozen=True)
class AudioInfo:
    codec: str
    channels: int
    sample_rate: int


@dataclass(frozen=True)
class MediaInfo:
    path: Path
    width: int
    height: int
    frame_rate: Fraction | None  # exact, so 23.976 is 24000/1001
    may_be_variable: bool
    duration: float | None  # seconds
    video_codec: str
    video_profile: str | None
    audio: tuple[AudioInfo, ...]
    sideways: bool = False  # stored on its side, as phones do
    pixel_shape: Fraction = Fraction(1)  # some old formats have pixels that aren't square
    picture_start: float = 0.0  # seconds. The sound can start first
    picture_ends: float | None = None  # seconds, for the kinds of file that really say

    @property
    def shape(self) -> float:
        """How wide the picture looks, compared with its height."""
        return self.width * self.pixel_shape / self.height


def read_media_info(
    path: str | Path, should_stop: Callable[[], bool] = lambda: False
) -> MediaInfo:
    """Read the specs of one video file. The file is never changed."""
    path = Path(path).absolute()
    if not path.exists():
        raise MediaError(f"{path.name} could not be found. It may have been moved or renamed.")
    if not path.is_file():
        raise MediaError(f"This is a folder, not a video file: {path}")
    return _parse(path, _run_ffprobe(path, should_stop))


def _run_ffprobe(path: Path, should_stop: Callable[[], bool]) -> dict:
    command = [
        "ffprobe", "-v", "error", "-of", "json",
        "-show_format", "-show_streams", str(path),
    ]
    with start(
        command, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
        encoding="utf-8", errors="replace",
    ) as process, stoppable(process, should_stop):
        output, _ = process.communicate()
    if process.returncode != 0:
        raise MediaError(
            f"Could not read {path.name}. "
            "It may be damaged, incomplete, or not a video file."
        )
    return json.loads(output)


def _parse(path: Path, data: dict) -> MediaInfo:
    streams = data.get("streams", [])
    # Cover art is stored as a video stream, so leave it out.
    videos = [
        s for s in streams
        if s.get("codec_type") == "video"
        and not s.get("disposition", {}).get("attached_pic")
    ]
    audios = [s for s in streams if s.get("codec_type") == "audio"]

    if not videos:
        if audios:
            raise MediaError(f"{path.name} has audio but no video.")
        raise MediaError(f"{path.name} has no video in it.")

    video = videos[0]
    width, height = video.get("width", 0), video.get("height", 0)
    if not width or not height:
        raise MediaError(f"Could not read the picture size of {path.name}.")
    pixel_shape = _fraction(video.get("sample_aspect_ratio", "").replace(":", "/")) or (
        Fraction(1))
    sideways = _rotation(video) % 180 == 90
    if sideways:
        # Report what a viewer sees.
        width, height, pixel_shape = height, width, 1 / pixel_shape

    frame_rate, may_be_variable = _frame_rate(video)
    container = data.get("format", {})
    duration = container.get("duration") or video.get("duration")
    picture_start = max(_seconds(video.get("start_time"))
                        - _seconds(container.get("start_time")), 0.0)
    # Only MP4 and MOV files store how long the last frame stays. For some other kinds,
    # ffprobe gives a guess.
    says = "mov" in container.get("format_name", "") and video.get("duration")

    return MediaInfo(
        path=path,
        width=width,
        height=height,
        frame_rate=frame_rate,
        may_be_variable=may_be_variable,
        duration=float(duration) if duration else None,
        video_codec=video.get("codec_name", "unknown"),
        video_profile=video.get("profile"),
        audio=tuple(
            AudioInfo(
                codec=a.get("codec_name", "unknown"),
                channels=int(a.get("channels", 0)),
                sample_rate=int(a.get("sample_rate", 0)),
            )
            for a in audios
        ),
        sideways=sideways,
        pixel_shape=pixel_shape,
        picture_start=picture_start,
        picture_ends=picture_start + _seconds(video["duration"]) if says else None,
    )


def _seconds(text: str | None) -> float:
    """Turn "1.400000" into a number. A time that is missing counts as 0."""
    return float(text) if text else 0.0


def _rotation(video: dict) -> int:
    for item in video.get("side_data_list", []):
        if "rotation" in item:
            return round(float(item["rotation"]))
    return 0


def _frame_rate(video: dict) -> tuple[Fraction | None, bool]:
    """Return the frame rate, and whether it may vary during the video.

    ffprobe gives two rates: the average, and a base rate that fits every
    frame. In a normal export they agree.
    """
    average = _fraction(video.get("avg_frame_rate"))
    base = _fraction(video.get("r_frame_rate"))
    if average is None or base is None:
        return average or base, False
    if rates_match(average, base):
        return base, False
    interlaced = video.get("field_order") in ("tt", "bb", "tb", "bt")
    if interlaced and rates_match(average * 2, base):
        # Interlaced video can report fields per second as its base rate.
        return base / 2, False
    return average, True


def rates_match(a: Fraction, b: Fraction) -> bool:
    """True for the same rate, allowing for rounding inside the file."""
    return abs(a - b) / b < RATE_TOLERANCE


def _fraction(text: str | None) -> Fraction | None:
    """Turn "24000/1001" into an exact number. "0/0" means unknown."""
    try:
        return Fraction(text or "0") or None
    except (ValueError, ZeroDivisionError):
        return None
