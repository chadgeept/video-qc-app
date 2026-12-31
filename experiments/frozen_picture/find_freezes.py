"""Finds places where a moving shot stops and then carries on in the same shot.

    python find_freezes.py VIDEO...            lists what it finds
    python find_freezes.py --score FOLDER      scores the clips from make_freezes.py
"""

import json
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

# How much the picture changes from one frame to the next, from 0 to 100.
STILL = 0.15  # up to this, nothing moves. Saving a video adds tiny changes
BLIP = 0.35  # a single frame up to this doesn't end a freeze
MOVING = 0.2  # from this, something really moves

SHORTEST = 0.33  # seconds
AROUND = 0.5  # seconds before and after that must be moving
MOSTLY = 0.8  # how many of those frames must be moving

# A cut is a sudden jump compared with the movement before it.
CUT = 5
CUT_TIMES = 4

# In a fade, the picture in the middle is the average of the ones around it. This is how
# far off it may be, compared with the whole change.
FADE = 0.2
FADE_STEP = 3  # frames between the pictures
WIDTH, HEIGHT = 160, 90
SIZE = WIDTH * HEIGHT


def read_changes(path: str) -> list[tuple[float, float]]:
    """The time of every frame, and how much it differs from the one before."""
    lines = subprocess.run(
        ["ffmpeg", "-v", "error", "-nostdin", "-i", path, "-map", "0:V:0", "-vf",
         "setpts=PTS-STARTPTS,scdet=t=100,metadata=mode=print:key=lavfi.scd.mafd:file=-", "-f", "null", "-"],
        capture_output=True, text=True, check=True).stdout.splitlines()
    times = [float(line.rpartition("pts_time:")[2]) for line in lines[0::2]]
    return list(zip(times, (float(line.partition("=")[2]) for line in lines[1::2])))


def still_parts(changes: list[float]) -> list[tuple[int, int]]:
    """Runs of frames that match the frame before. The held frame comes first."""
    parts, start = [], None
    for number, change in enumerate([*changes, 100.0]):
        if start is None:
            if change <= STILL and number:
                start = number - 1
        elif change > STILL:
            following = changes[number + 1] if number + 1 < len(changes) else 100.0
            if change <= BLIP and following <= STILL:
                continue
            parts.append((start, number))
            start = None
    return parts


def candidates(frames: list[tuple[float, float]]) -> list[tuple[int, int]]:
    """Still parts with movement on both sides, that don't begin with a cut."""
    changes = [change for _, change in frames]
    found = []
    for start, end in still_parts(changes):
        if start == 0 or end >= len(frames):
            continue
        seconds = frames[end][0] - frames[start][0]
        if seconds < SHORTEST:
            continue
        near = max(round(AROUND * (end - start) / seconds), 2)
        before = changes[max(start - near, 1):start]
        after = changes[end + 1:end + 1 + near]
        if _moving(before) and _moving(after) and not _is_cut(changes[start], before):
            found.append((start, end))
    return found


def _moving(changes: list[float]) -> bool:
    return bool(changes) and (
        sum(change >= MOVING for change in changes) >= MOSTLY * len(changes))


def _is_cut(change: float, before: list[float]) -> bool:
    return change > max(CUT, CUT_TIMES * sorted(before)[len(before) // 2])


def pictures(path: str, seconds: float, count: int) -> list[bytes]:
    """Small gray pictures of the frames from this time on."""
    data = subprocess.run(
        ["ffmpeg", "-v", "error", "-nostdin", "-ss", f"{max(seconds, 0):.4f}", "-i", path,
         "-map", "0:V:0", "-frames:v", str(count), "-vf",
         f"scale={WIDTH}:{HEIGHT}:flags=area,format=gray", "-f", "rawvideo", "-"],
        capture_output=True, check=True).stdout
    return [data[i:i + SIZE] for i in range(0, len(data), SIZE)]


def fade_error(shown: list[bytes]) -> float:
    """Near 0 for a steady fade, and higher for anything that moves."""
    if len(shown) <= 2 * FADE_STEP:
        return 1.0
    first, middle, last = shown[0], shown[FADE_STEP], shown[2 * FADE_STEP]
    whole = sum(abs(a - b) for a, b in zip(first, last))
    off = sum(abs(m - (a + b) / 2) for a, m, b in zip(first, middle, last))
    return off / whole if whole else 1.0


def find(path: str) -> list[dict]:
    frames = read_changes(path)
    found = []
    for start, end in candidates(frames):
        count = 2 * FADE_STEP + 1
        early = frames[max(start - count + 1, 0)][0] - 0.01
        late = frames[end - 1][0] - 0.01
        before = fade_error(pictures(path, early, count))
        after = fade_error(pictures(path, late, count))
        found.append({"start": round(frames[start][0], 2), "end": round(frames[end][0], 2),
                      "before": round(before, 2), "after": round(after, 2),
                      "reported": min(before, after) > FADE})
    return found


def score(folder: Path) -> None:
    made = json.loads((folder / "freezes.json").read_text())
    with ThreadPoolExecutor(4) as pool:
        results = list(pool.map(find, [str(folder / one["clip"]) for one in made]))
    hits = 0
    for one, found in zip(made, results):
        hit = any(f["reported"] and f["start"] < one["end"] and f["end"] > one["start"]
                  for f in found)
        hits += hit
        kind = "jumps ahead" if one["jumps"] else "carries on"
        print("found " if hit else "MISSED", one["clip"], f"{one['film_time']:7.2f}",
              one["seconds"], one["quality"], kind, found)
    print(f"{hits} of {len(made)} found")


if __name__ == "__main__":
    if sys.argv[1] == "--score":
        score(Path(sys.argv[2]))
    else:
        for video in sys.argv[1:]:
            print(video, *(find(video) or ["nothing"]), sep="\n  ")
