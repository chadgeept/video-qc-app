"""Decides whether sound is coming from only one side, or is much louder there.

This often happens when one microphone was recorded to one side. It is easy to
miss on laptop speakers, and obvious in a theater or on headphones.
"""

from video_qc.core.findings import Finding, Outcome, Section
from video_qc.media.sound import QUIET, SHORTEST, SoundScan

NAME = "Sound on one side"

# Stereo moves around, so this many seconds are judged together. The limits were chosen
# and tested in experiments/stereo_problems.
WINDOW = 10
LOPSIDED = 7  # dB between the two sides

# An unused microphone input can hiss too loudly to count as quiet. So a side is also
# missing when it is this quiet and far below the other one. The limits were chosen and
# tested in experiments/short_one_sided.
HISS = -40  # dB, the loudest a missing side can be
FAR_BELOW = 15  # dB below the other side
ENOUGH = 2  # whole seconds that are like this
PAUSE = 5  # seconds with nobody talking that can come in between

Span = tuple[float, float]  # start and end, in seconds


def check_sides(scan: SoundScan) -> list[Finding]:
    if scan.surround and scan.average is not None:
        # Say so, or no warning would look like the sides had passed.
        return [Finding(NAME, "surround", Outcome.PASS, "surround sound, so not compared")]
    findings = [
        *_missing("left", scan.right_quiet, scan.left_not_loud, scan),
        *_missing("right", scan.left_quiet, scan.right_not_loud, scan),
    ]
    findings += [
        Finding(NAME, f"louder_{side}", Outcome.REVIEW, f"much louder on the {side}",
                scan.section(start, min(end, scan.duration)))
        for side, start, end in _lopsided(_without(findings, scan.sides))
    ]
    return sorted(findings, key=lambda finding: finding.section.start)


def _without(findings: list[Finding], sides: tuple) -> tuple:
    """Blank the seconds that have a side missing. That is the bigger problem, so only it
    is reported there, but a lopsided part around it still counts."""
    nothing = (float("-inf"), float("-inf"))
    return tuple(
        nothing if any(second < found.section.end and found.section.start < second + 1
                       for found in findings) else levels
        for second, levels in enumerate(sides))


def _lopsided(sides: tuple[tuple[float, float], ...]) -> list[tuple[str, int, int]]:
    """Which side is much louder, and from which second to which."""
    power = [[10 ** (level / 10) for level in second] for second in sides]
    found: list[list] = []
    for start in range(len(power) - WINDOW + 1):
        left, right = (sum(side) / WINDOW for side in zip(*power[start:start + WINDOW]))
        if max(left, right) <= 10 ** (QUIET / 10) or (
                max(left, right) < min(left, right) * 10 ** (LOPSIDED / 10)):
            continue
        side = "left" if left > right else "right"
        if found and found[-1][0] == side and start <= found[-1][2]:
            found[-1][2] = start + WINDOW
        else:
            found.append([side, start, start + WINDOW])
    return [(side, *_trim(side, start, end, sides)) for side, start, end in found]


def _trim(side: str, start: int, end: int, sides) -> tuple[int, int]:
    """Leave out the seconds at either end that only came along with their window."""
    def is_louder(second: int) -> bool:
        left, right = sides[second]
        return (left - right if side == "left" else right - left) >= LOPSIDED

    louder = [second for second in range(start, end) if is_louder(second)]
    return (louder[0], louder[-1] + 1) if louder else (start, end)


def _missing(
    side: str,
    other_quiet: tuple[Section, ...],
    side_not_loud: tuple[Section, ...],
    scan: SoundScan,
) -> list[Finding]:
    """Find where the other side is missing while this side is clearly heard."""
    # Two ways to find it. The first gives exact times but only allows very faint hiss.
    spans = [*_nearly_silent(other_quiet, side_not_loud), *_only_hiss(side, scan)]
    joined: list[Span] = []
    for start, end in sorted(spans):
        if joined and start <= joined[-1][1]:
            joined[-1] = (joined[-1][0], max(end, joined[-1][1]))
        else:
            joined.append((start, end))
    return [Finding(
        NAME, f"all_{side}" if _is_everywhere(side, span, other_quiet, scan)
        else f"only_{side}", Outcome.REVIEW, f"sound only on the {side}",
        scan.section(*span),
    ) for span in joined]


def _nearly_silent(
    other_quiet: tuple[Section, ...], side_not_loud: tuple[Section, ...]
) -> list[Span]:
    spans = []
    for quiet in other_quiet:
        heard = _remove((quiet.start, quiet.end), side_not_loud)
        if sum(end - start for start, end in heard) >= SHORTEST:
            # Pauses in between are part of the same problem, so report it once.
            spans.append((heard[0][0], heard[-1][1]))
    return spans


def _only_hiss(side: str, scan: SoundScan) -> list[Span]:
    """Where the other side is far below this one, second by second."""
    runs: list[list[int]] = [[]]
    for second, (left, right) in enumerate(scan.sides):
        this, other = (left, right) if side == "left" else (right, left)
        if other >= HISS or (runs[-1] and second - runs[-1][-1] > PAUSE + 1):
            runs.append([])
        if other < HISS and this > QUIET and this - other >= FAR_BELOW:
            runs[-1].append(second)
    return [(float(run[0]), min(run[-1] + 1.0, scan.duration))
            for run in runs if len(run) >= ENOUGH]


def _is_everywhere(
    side: str, span: Span, other_quiet: tuple[Section, ...], scan: SoundScan
) -> bool:
    """Whether the other side is missing for the whole video."""
    # Allow for silence before the first sound and after the last one.
    if any(quiet.start <= SHORTEST and quiet.end >= scan.duration - SHORTEST
           for quiet in other_quiet):
        return True
    return span[0] <= SHORTEST and span[1] >= scan.duration - SHORTEST


def _remove(span: Span, sections: tuple[Section, ...]) -> list[Span]:
    """What is left of a span after taking the sections out of it."""
    left = []
    start, end = span
    for section in sections:  # already in order
        if section.end <= start or section.start >= end:
            continue
        if section.start > start:
            left.append((start, section.start))
        start = max(start, section.end)
    if start < end:
        left.append((start, end))
    return left
