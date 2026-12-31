"""Tells a fade through black from a sudden flash of black.

A fade darkens a little with every frame. A gap between two clips cuts straight to
black, and straight back.
"""

from pathlib import Path

from video_qc.core.findings import Section

WIDTH, HEIGHT = 32, 18  # a tiny gray picture of every frame is enough
SIZE = WIDTH * HEIGHT

NEARBY = 0.5  # how many seconds to look at on each side of the black
RISE = 5  # how much brighter the picture must get, from 0 to 255
BIGGEST_STEP = 0.35  # of that rise, in one frame
FIRST_STEP = 3  # times the average step just after it
AFTER = 4  # how many frames that average covers
TINY = 3  # a first step this small is never a cut
WOBBLE = 0.5  # how much darker a frame may get in the middle of a fade


def is_fade(section: Section, pictures: Path) -> bool:
    """True if the picture fades on both sides. A cut on either side could be a gap."""
    if section.end <= section.start:  # a video with only one frame
        return False
    count = pictures.stat().st_size // SIZE
    nearby = max(round(NEARBY * section.frames / (section.end - section.start)), 1)
    first = max(section.start_frame - nearby, 0)
    last = min(section.end_frame + nearby, count)
    with open(pictures, "rb") as file:
        file.seek(first * SIZE)
        found = file.read((last - first) * SIZE)
    levels = [sum(found[at:at + SIZE]) / SIZE for at in range(0, len(found), SIZE)]
    before = levels[:section.start_frame - first + 1]
    after = levels[section.end_frame - 1 - first:]
    return brightens_smoothly(before[::-1]) and brightens_smoothly(after)


def brightens_smoothly(levels: list[float]) -> bool:
    """levels is the brightness of each frame, going away from the black."""
    rising = list(levels[:1])
    for level in levels[1:]:
        if level < max(rising) - WOBBLE:
            break
        rising.append(level)
    steps = [after - before for before, after in zip(rising, rising[1:])]
    if len(steps) < 2 or rising[-1] - rising[0] < RISE:
        return False
    following = steps[1:1 + AFTER]
    return (max(steps) <= BIGGEST_STEP * (rising[-1] - rising[0])
            and steps[0] <= max(FIRST_STEP * sum(following) / len(following), TINY))
