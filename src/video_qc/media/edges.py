"""Finds black bars, using one picture of the brightest each pixel ever gets.

A single dark scene can look like it has bars. Over a whole video, only real bars stay
black, so they show up as a straight, sharp edge in that picture.
"""

from dataclasses import dataclass
from pathlib import Path

LIT = 28  # from 0 to 255. Saving a video makes black a little brighter than 0
SCALE = 2  # the picture is half size, which is plenty and quicker to read

# How much of a line must be lit, compared with the fullest line.
SOLID = 0.8  # the picture
EMPTY = 0.5  # a bar. Captions inside it can light some of it
FILLED = 0.9  # how much of the picture must be lit, or it could be words on black


@dataclass(frozen=True)
class Edges:
    """How thick the black is on each side, in pixels, as stored in the file."""

    top: int
    bottom: int
    left: int
    right: int


def find_edges(picture: Path) -> Edges | None:
    """None means that it can't tell, such as when the video is very dark."""
    if not picture.exists():
        return None
    width, height, pixels = _read(picture)
    lit = pixels.translate(bytes(number >= LIT for number in range(256)))
    rows = [lit.count(1, row * width, (row + 1) * width) for row in range(height)]
    columns = [lit[column::width].count(1) for column in range(width)]
    if not any(rows):
        return None
    sides = [_border(lines) for lines in (rows, rows[::-1], columns, columns[::-1])]
    if None in sides:
        return None
    top, bottom, left, right = sides
    inside = (width - left - right) * (height - top - bottom)
    filled = sum(
        lit.count(1, row * width + left, (row + 1) * width - right)
        for row in range(top, height - bottom))
    if filled < FILLED * inside:
        return None
    return Edges(*(side * SCALE for side in sides))


def _border(lines: list[int]) -> int | None:
    """How many lines are empty before the picture starts. None if it has no sharp edge."""
    fullest = max(lines)
    first = next(number for number, count in enumerate(lines)
                 if count >= SOLID * fullest)
    # The line where they meet can be a mix of both.
    if any(count >= EMPTY * fullest for count in lines[:max(first - 1, 0)]):
        return None
    return first


def _read(picture: Path) -> tuple[int, int, bytes]:
    """Read a PGM file, which is three lines of text and then the pixels."""
    _, size, _, pixels = picture.read_bytes().split(b"\n", 3)
    width, height = map(int, size.split())
    return width, height, pixels
