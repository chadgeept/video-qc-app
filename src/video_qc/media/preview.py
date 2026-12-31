"""Still pictures and a sound wave, so people can see where a problem is.

These are only for looking at. The checks never use them.
"""

import subprocess
import time
from array import array
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from video_qc.media.ffmpeg import start, stop, stoppable

WIDEST = 1280  # pixels, plenty for a preview
SLOWEST = 20  # seconds to wait for one picture

BARS = 240  # how many bars the sound wave has
SAMPLES = 4000  # a second, enough to see how loud it is
LOUDEST = 32768


@dataclass(frozen=True)
class Wave:
    """How loud each side is along the video, from 0 to 1."""

    left: tuple[float, ...]
    right: tuple[float, ...]


def grab_still(
    path: Path, seconds: float, should_stop: Callable[[], bool] = lambda: False,
) -> bytes:
    """One picture from a video, or nothing if there isn't one there."""
    command = [
        "ffmpeg", "-nostdin", "-v", "error", "-ss", f"{max(seconds, 0):.4f}",
        "-i", str(path), "-map", "0:v:0", "-frames:v", "1",
        "-vf", f"scale='min({WIDEST},iw)':-2", "-c:v", "bmp", "-f", "image2pipe", "-",
    ]
    with start(command, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL) as process:
        give_up = time.monotonic() + SLOWEST
        while True:
            try:
                return process.communicate(timeout=0.1)[0]
            except subprocess.TimeoutExpired:
                if should_stop() or time.monotonic() > give_up:
                    stop(process)
                    return b""


def read_wave(
    path: Path, duration: float, should_stop: Callable[[], bool] = lambda: False,
) -> Wave:
    """Listen to the first sound track. The video must have one."""
    command = [
        "ffmpeg", "-nostdin", "-v", "error", "-i", str(path), "-map", "0:a:0",
        # Sound can start late, so keep it lined up with the picture.
        "-af", f"aresample={SAMPLES}:async=1:first_pts=0",
        "-ac", "2", "-f", "s16le", "-",
    ]
    # Each sample is two bytes for the left and two for the right.
    size = max(round(duration * SAMPLES / BARS), 1) * 4
    left, right = [], []
    with (
        start(command, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL) as process,
        stoppable(process, should_stop),
    ):
        while len(left) < BARS and (data := process.stdout.read(size)):
            samples = array("h", data[:len(data) // 4 * 4])
            left.append(_loudest(samples[0::2]))
            right.append(_loudest(samples[1::2]))
        stop(process)  # it can have more to say than there is room for
    silence = [0.0] * (BARS - len(left))  # the sound can end before the picture
    return Wave(tuple(left + silence), tuple(right + silence))


def _loudest(samples: array) -> float:
    return max(max(samples), -min(samples)) / LOUDEST if samples else 0.0
