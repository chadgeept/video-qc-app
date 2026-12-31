"""An assignment: what a teacher asks for, saved as a small file to share.

The file is plain text (JSON). It comes from someone else's computer, so nothing
in it is trusted until it has been checked.
"""

import json
from dataclasses import dataclass
from pathlib import Path

from video_qc import __version__
from video_qc.core.specs import ExpectedSpecs
from video_qc.core.units import (
    clock, format_channels, parse_frame_rate, parse_length, parse_resolution, parse_shape,
)

FILE_ENDING = ".videoqc"
FORMAT = 1  # goes up if the file ever changes in a way older apps can't read
LONGEST_NAME = 80
BIGGEST_FILE = 10_000  # bytes. A real one is under 500.
SETTINGS = {
    "resolution", "shape", "no_bars", "frame_rate", "shortest", "longest", "needs_sound",
    "loudness", "highest_peak", "channels",
}
CHANNELS = {"mono": 1, "stereo": 2}
QUIETEST = -70  # LUFS, where the loudness standard stops counting


class AssignmentError(Exception):
    """An assignment could not be opened. The message is ready to show."""


@dataclass(frozen=True)
class Assignment:
    name: str
    expected: ExpectedSpecs

    def __post_init__(self):
        if not self.name.strip():
            raise ValueError("Give the assignment a name.")
        if self.expected == ExpectedSpecs():
            raise ValueError("Choose at least one thing for the video to match.")
        shortest, longest = self.expected.shortest, self.expected.longest
        if None not in (shortest, longest) and shortest > longest:
            raise ValueError("The shortest length is longer than the longest length.")
        if None not in (self.expected.resolution, self.expected.shape):
            raise ValueError("Choose a picture size or a shape, not both.")


def save_assignment(assignment: Assignment, path: str | Path) -> None:
    """Write the file. Anything the teacher left open is left out of it."""
    expected = assignment.expected
    data: dict = {"format": FORMAT, "name": assignment.name}
    if expected.resolution is not None:
        data["resolution"] = "{}x{}".format(*expected.resolution)
    if expected.shape is not None:
        data["shape"] = f"{expected.shape.numerator}:{expected.shape.denominator}"
    if expected.no_bars:
        data["no_bars"] = True
    if expected.frame_rate is not None:
        data["frame_rate"] = str(expected.frame_rate)  # exact, like 24000/1001
    if expected.shortest is not None:
        data["shortest"] = clock(expected.shortest)
    if expected.longest is not None:
        data["longest"] = clock(expected.longest)
    if expected.needs_sound:
        data["needs_sound"] = True
    if expected.loudness is not None:
        data["loudness"] = list(expected.loudness)
    if expected.highest_peak is not None:
        data["highest_peak"] = expected.highest_peak
    if expected.channels is not None:
        data["channels"] = format_channels(expected.channels)
    text = json.dumps(data, indent=2, ensure_ascii=False)
    Path(path).write_text(text + "\n", encoding="utf-8")


def load_assignment(path: str | Path) -> Assignment:
    """Read an assignment file, or raise an AssignmentError that says why not."""
    path = Path(path)
    damaged = AssignmentError(
        f"{path.name} is damaged or is not an assignment. Ask your teacher for a "
        "new copy."
    )
    try:
        with path.open("rb") as file:
            raw = file.read(BIGGEST_FILE + 1)
    except OSError:
        raise AssignmentError(
            f"{path.name} could not be opened. Check that it is still there."
        ) from None
    if len(raw) > BIGGEST_FILE:
        raise damaged
    try:
        data = json.loads(raw.decode("utf-8-sig"))
    except (ValueError, RecursionError):
        raise damaged from None
    if not isinstance(data, dict) or not isinstance(data.get("format"), int):
        raise damaged
    # Skipping a setting we don't know could tell a student that all is well when
    # it isn't, so stop instead.
    if data["format"] != FORMAT or data.keys() - SETTINGS - {"format", "name"}:
        raise AssignmentError(
            f"{path.name} was made with a different version of Video QC. Ask "
            f"your teacher which version to use. This is version {__version__}."
        )
    try:
        return _read(data)
    except (ValueError, TypeError, AttributeError):
        raise damaged from None


def _read(data: dict) -> Assignment:
    def setting(key, parse):
        return parse(data[key]) if key in data else None

    def yes_or_no(key):
        if not isinstance(data.get(key, False), bool):
            raise ValueError(f"{key} must be true or false")
        return data.get(key, False)

    return Assignment(
        " ".join(data["name"].split())[:LONGEST_NAME] if "name" in data else "",
        ExpectedSpecs(
            resolution=setting("resolution", parse_resolution),
            shape=setting("shape", parse_shape),
            no_bars=yes_or_no("no_bars"),
            frame_rate=setting("frame_rate", parse_frame_rate),
            shortest=setting("shortest", parse_length),
            longest=setting("longest", parse_length),
            needs_sound=yes_or_no("needs_sound"),
            loudness=setting("loudness", _range),
            highest_peak=setting("highest_peak", _level),
            channels=setting("channels", _channels),
        ),
    )


def _level(value) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not (
            QUIETEST <= value <= 0):
        raise ValueError(f"levels go from {QUIETEST} to 0")
    return value


def _range(value) -> tuple[float, float]:
    low, high = map(_level, value)
    if low >= high:
        raise ValueError("the lowest level comes first")
    return low, high


def _channels(value) -> int:
    if value not in CHANNELS:
        raise ValueError("channels must be mono or stereo")
    return CHANNELS[value]
