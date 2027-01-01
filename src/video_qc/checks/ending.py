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
    place = sound.section(round(ends, 2), round(sound.ends, 2))
    return [Finding(NAME, "picture_ends_early", Outcome.REVIEW,
                    "the picture ends before the sound", place)]
