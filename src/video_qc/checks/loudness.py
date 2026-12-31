"""Decides whether some of the sound is far too loud or far too quiet.

Each moment is compared with the rest of the same video, because one video can be
quieter than another and still be fine. The limits come from real videos. See
docs/decisions.md.
"""

from itertools import accumulate
from math import log10
from statistics import median

from video_qc.core.findings import Finding, Outcome, Section
from video_qc.media.sound import NOTHING, SILENT, STEP, SoundScan

NAME = "Loudness"

# How far from the video's usual loudness is too far.
MUCH_LOUDER = 12  # dB
MUCH_QUIETER = 27  # dB, because pauses and quiet scenes are normal

SHORTEST_LOUD = 0.5  # seconds
SHORTEST_QUIET = 1.5  # a real video had a fine pause of 1.4

# A smaller drop is normal for a moment, but not when it goes on and on.
QUIETER = 12  # dB
LONG_QUIET = 5.0  # seconds
SMOOTHING = 3.0  # seconds, so that gaps between words don't matter

# A voice that is turned down can still have words above that limit, because every video has louder
# and quieter parts. What gives a mistake away is that it drops suddenly, then jumps back.
SUDDEN = 8  # dB, on both sides
BESIDE = 2.0  # seconds to compare on each side of a drop or jump
AROUND = 5.0  # seconds before and after the whole part
LONGEST_SUDDEN = 30.0  # seconds
BELOW_USUAL = 5  # dB, or the normal part between two loud mistakes would count

# A file can't hold anything above 0 dB, so louder waves get their tops cut off.
# One loud moment can touch the top, but staying there is a problem. Exporting to
# AAC makes cut-off waves wobble a little, so the limit is just below the top.
TOP = -0.5  # dB
SHORTEST_AT_TOP = 1.0  # seconds

QUIET_VIDEO = -33  # LUFS. Good videos measured from -25 to -17.

MEMORY = 0.4  # each reading covers this many seconds, up to that moment
EDGE = 0.5  # seconds
FADED = 0.3  # seconds of silence. Many exports end with a tiny gap that isn't a fade.


def check_loudness(scan: SoundScan) -> list[Finding]:
    if scan.average is None:  # there was nothing to hear
        return []
    if scan.average < QUIET_VIDEO:
        return [Finding(NAME, "all_quiet", Outcome.REVIEW,
                        "the whole video is very quiet")]
    if not any(level > NOTHING for level in scan.loudness):
        return []  # no part of it could be measured, so there is nothing to compare
    smooth = _smooth(scan.loudness)
    usual = _usual(scan.loudness)
    distorted = _stretches([peak >= TOP for peak in scan.peaks], SHORTEST_AT_TOP)
    loud = [
        (start, max(end - MEMORY + STEP, start + STEP))
        for start, end in _stretches(
            [level > usual + MUCH_LOUDER for level in scan.loudness],
            SHORTEST_LOUD)
    ]
    loud = [span for span in loud if not any(_touch(span, d) for d in distorted)]
    quiet = [
        (max(start - MEMORY + STEP, 0.0), end)
        for start, end in _stretches(
            [level < usual - MUCH_QUIETER for level in scan.loudness],
            SHORTEST_QUIET)
        if not _is_fade(start, end, scan)
    ]
    long_quiet, fades = _long_quiet(smooth, usual, scan)
    long_quiet += [span for span in _sudden_quiet(usual, scan) if not any(
        _touch(span, other) for other in long_quiet + fades)]
    quiet = sorted(long_quiet + [span for span in quiet if not any(
        _touch(span, long) for long in long_quiet + fades)])
    return [
        Finding(NAME, kind, Outcome.REVIEW, words, scan.section(*span))
        for kind, words, spans in (
            ("distorted", "sound at the top of its range", distorted),
            ("too_loud", "much louder than the rest", loud),
            ("too_quiet", "much quieter than the rest", quiet),
        )
        for span in spans
    ]


def _smooth(loudness: tuple[float, ...]) -> list[float]:
    """Average each reading with the ones around it."""
    half = round(SMOOTHING / STEP / 2)
    # Decibels can't be averaged directly, so turn them into power and back.
    totals = [0.0, *accumulate(10 ** (max(level, -100) / 10) for level in loudness)]
    smooth = []
    for number in range(len(loudness)):
        first, last = max(number - half, 0), min(number + half + 1, len(loudness))
        smooth.append(10 * log10((totals[last] - totals[first]) / (last - first)))
    return smooth


def _usual(loudness: tuple[float, ...]) -> float:
    """The middle reading, after setting the quiet parts aside.

    An average is pulled up by a loud mistake. A plain middle reading is pulled down
    when more than half of the video is too quiet.
    """
    heard = sorted(level for level in loudness if level > NOTHING)
    fairly_loud = heard[len(heard) * 3 // 4]
    return median(level for level in heard if level >= fairly_loud - QUIETER)


def _long_quiet(
    smooth: list[float], usual: float, scan: SoundScan
) -> tuple[list[tuple[float, float]], list[tuple[float, float]]]:
    """Find long parts that can still be heard, but are quieter than they should be.

    Gives the mistakes first, then the quiet openings and endings that fade.
    """
    limit = usual - QUIETER
    silent = [False] * len(smooth)
    for section in scan.silent:  # the silence check reports these
        for number in range(int(section.start / STEP),
                            min(int(section.end / STEP) + 1, len(smooth))):
            silent[number] = True
    mistakes, fades = [], []
    faded = round(FADED / STEP)
    for start, end in _stretches(
            [level < limit and not quiet for level, quiet in zip(smooth, silent)],
            LONG_QUIET):
        # Smoothing hides the edges, so follow the real readings out to them.
        first, last = round(start / STEP), round(end / STEP)
        while first > 0 and scan.loudness[first - 1] < limit and not silent[first - 1]:
            first -= 1
        while (last < len(smooth) and scan.loudness[last] < limit
               and not silent[last]):
            last += 1
        # Opening or closing with a fade is a choice. A mistake just starts or stops.
        opens = first * STEP <= EDGE and max(scan.peaks[:faded]) < SILENT
        closes = (last * STEP >= scan.duration - EDGE
                  and max(scan.peaks[-faded:]) < SILENT)
        into_the_end = any(
            section.end >= scan.duration - EDGE and section.start <= last * STEP + EDGE
            for section in scan.silent)
        out_of_the_start = any(
            section.start <= EDGE and section.end >= first * STEP - EDGE
            for section in scan.silent)
        is_fade = opens or closes or into_the_end or out_of_the_start
        (fades if is_fade else mistakes).append(
            (round(max(first * STEP - MEMORY + STEP, 0.0), 3),
             round(min(last * STEP, scan.duration), 3)))
    return mistakes, fades


def _sudden_quiet(usual: float, scan: SoundScan) -> list[tuple[float, float]]:
    """Find parts that drop suddenly and jump back, as when one clip is turned down.

    The louder moments inside are compared with ordinary moments outside, so gaps between
    words don't look like a drop.
    """
    levels = scan.loudness
    beside, around, blur = (round(length / STEP) for length in (BESIDE, AROUND, MEMORY))
    drops, jumps = [0.0] * len(levels), [0.0] * len(levels)
    for at in range(beside, len(levels) - beside - blur):
        before, after = levels[at - beside:at], levels[at + blur:at + blur + beside]
        drops[at] = median(before) - _louder_moments(after)
        jumps[at] = median(after) - _louder_moments(before)
    ends = _steepest(jumps)
    found = []
    for start in _steepest(drops):
        for end in ends:
            if not LONG_QUIET <= round((end - start) * STEP, 3) <= LONGEST_SUDDEN:
                continue
            inside = _louder_moments(levels[start + blur:end])
            outside = min(median(levels[max(start - around, 0):start]),
                          median(levels[end + blur:end + blur + around]))
            span = (round(start * STEP, 3), round(end * STEP, 3))
            silent = sum(max(min(part.end, span[1]) - max(part.start, span[0]), 0)
                         for part in scan.silent)
            # Comparing like with like as well, so that a small change in steady sound is fine.
            drop = outside - median(levels[start + blur:end])
            if (outside - inside >= SUDDEN and drop >= QUIETER
                    and inside < usual - BELOW_USUAL
                    and silent < (span[1] - span[0]) / 2):  # or it is missing, not quiet
                found.append(span)
                break
    return found


def _louder_moments(levels) -> float:
    """What the louder moments reach, leaving out the loudest few."""
    return sorted(levels)[len(levels) * 4 // 5]


def _steepest(steps: list[float]) -> list[int]:
    """The steepest place in each group of readings that change enough."""
    found: list[int] = []
    last = None
    for number, step in enumerate(steps):
        if step < SUDDEN:
            continue
        if last is not None and number == last + 1:
            if step > steps[found[-1]]:
                found[-1] = number
        else:
            found.append(number)
        last = number
    return found


def _is_fade(start: float, end: float, scan: SoundScan) -> bool:
    """Whether this is a fade at either end, or leads in or out of silence.

    The silence check already reports the silence itself.
    """
    if start <= EDGE or end >= scan.duration - EDGE:
        return True
    return any(_touch((start - EDGE, end + EDGE), (silent.start, silent.end))
               for silent in scan.silent)


def _stretches(matches: list[bool], shortest: float) -> list[tuple[float, float]]:
    """Find where readings match for long enough. One odd reading doesn't split it."""
    spans: list[list[int]] = []
    for number, match in enumerate(matches):
        if not match:
            continue
        if spans and number - spans[-1][1] <= 2:
            spans[-1][1] = number
        else:
            spans.append([number, number])
    found = [(round(first * STEP, 3), round((last + 1) * STEP, 3))
             for first, last in spans]
    return [(start, end) for start, end in found if end - start >= shortest - 0.001]


def _touch(one: tuple[float, float], other: tuple[float, float]) -> bool:
    return one[0] < other[1] and other[0] < one[1]
