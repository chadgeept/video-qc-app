"""Decides whether black bars around the picture could be a mistake.

Even bars on two sides are a common choice, so they are only a note. An assignment can
say that there shouldn't be any.
"""

from video_qc.core.findings import Finding, Outcome
from video_qc.media.edges import Edges
from video_qc.media.probe import MediaInfo

NAME = "Black bars"

# Thinner than this is hard to see, and could be a rounding error in an export.
THINNEST = 0.01  # of the picture's height or width
FEWEST = 8  # pixels


def check_bars(edges: Edges | None, info: MediaInfo) -> list[Finding]:
    if edges is None:
        return []
    up_down, across = _axes(edges, info)
    places = bars_on(edges, info)
    if places == ["on all four sides"]:
        return [_finding("border", Outcome.REVIEW, "black on all four sides")]
    if _uneven(*up_down, info.height) or _uneven(*across, info.width):
        return [_finding("uneven_bars", Outcome.REVIEW, "black bars that don't match")]
    if places:
        kind = "bars_top" if places == ["at the top and bottom"] else "bars_sides"
        return [_finding(kind, Outcome.PASS, f"black bars, {places[0]}")]
    return []


def bars_on(edges: Edges, info: MediaInfo) -> list[str]:
    """Where there are bars, the way a viewer sees it."""
    up_down, across = _axes(edges, info)
    places = [words for words, sides, size in (
        ("at the top and bottom", up_down, info.height),
        ("at the left and right", across, info.width))
        if max(sides) >= _thinnest(size)]
    return ["on all four sides"] if len(places) == 2 else places


def _axes(edges: Edges, info: MediaInfo) -> tuple[tuple[int, int], tuple[int, int]]:
    up_down, across = (edges.top, edges.bottom), (edges.left, edges.right)
    return (across, up_down) if info.sideways else (up_down, across)


def _uneven(one: int, other: int, size: int) -> bool:
    return abs(one - other) >= _thinnest(size)


def _thinnest(size: int) -> float:
    return max(size * THINNEST, FEWEST)


def _finding(kind: str, outcome: Outcome, message: str) -> Finding:
    return Finding(NAME, kind, outcome, message)
