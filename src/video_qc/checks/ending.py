"""Decides whether the picture stops before the sound does.

This often means that some sound was left over after the last clip, or that the last clip
is missing. The opposite, sound that stops first, is silence at the end. See silence.py.
"""

from video_qc.core.findings import Finding, Outcome
from video_qc.media.black import BlackScan
from video_qc.media.probe import MediaInfo
from video_qc.media.sound import SoundScan

NAME = "Ending"

# The two never end at exactly the same moment, because sound is saved in blocks that don't
# line up with the frames. In 20 finished videos, the sound ran on for up to 0.03 seconds, and
# 0.12 was the most that a test export could be made to do. A whole second is well clear of
# that, and is the least that the times on screen can show.
NOTICEABLE = 1.0  # seconds

# For the same reason, 8 seconds of sound can seem to end at 7.98. Times are shown without
# their fraction, so that would say 0:07. The picture ends on a frame, so it doesn't need this.
JUST_SHORT = 0.05  # seconds


def check_ending(picture: BlackScan, sound: SoundScan, info: MediaInfo) -> list[Finding]:
    if sound.ends is None:  # no sound, or none that could be read
        return []
    ends = info.picture_start + picture.length
    allowed = NOTICEABLE
    if info.picture_ends is not None:
        # A screen recording only adds a frame when something moves, so the last one can
        # stay for a while. These files say for how long.
        ends = max(ends, info.picture_ends)
    else:
        # Other files don't say, so it could stay for as long as any frame before it.
        allowed = max(allowed, picture.longest_frame)
    if sound.ends - ends < allowed:
        return []
    # Files round their times, and 7.9999 seconds must not be shown as 0:07.
    place = sound.section(round(ends, 2), _whole_if_close(sound.ends))
    return [Finding(NAME, "picture_ends_early", Outcome.REVIEW,
                    "the picture ends before the sound", place)]


def _whole_if_close(seconds: float) -> float:
    """Turn 7.98 into 8.0, but leave 7.9 alone."""
    whole = round(seconds)
    return float(whole) if 0 <= whole - seconds <= JUST_SHORT else round(seconds, 2)
