"""Finds sound that is much louder on one side, or that cancels itself out.

    python find_problems.py FILE [FROM TO]     lists what it finds
    python find_problems.py --score FOLDER     scores the clips from make_problems.py
"""

import json
import subprocess
import sys
from concurrent.futures import ProcessPoolExecutor
from math import log10
from pathlib import Path

WINDOW = 10  # seconds that are judged together, because stereo moves around
QUIET = -45  # dB. Below this there is too little to judge
LOPSIDED = 7  # dB between the two sides
CANCELLING = 5  # dB more in what differs between the sides than in what they share


def levels(path: str) -> list[list[float]]:
    """The power of the left, the right, what they share and what differs, each second."""
    text = subprocess.run(
        ["ffmpeg", "-v", "error", "-nostdin", "-i", path, "-map", "0:a:0", "-af",
         "aresample=48000,aformat=channel_layouts=stereo,"
         "pan=4c|c0=c0|c1=c1|c2=0.5*c0+0.5*c1|c3=0.5*c0-0.5*c1,asetnsamples=48000,"
         "astats=metadata=1:reset=1:measure_perchannel=RMS_level:measure_overall=none,"
         "ametadata=mode=print:file=-", "-f", "null", "-"],
        capture_output=True, text=True, check=True).stdout
    seconds: list[list[float]] = []
    for line in text.splitlines():
        if line.startswith("frame:"):
            seconds.append([])
        elif "RMS_level=" in line:
            seconds[-1].append(10 ** (float(line.partition("=")[2]) / 10))
    return seconds


def windows(seconds: list[list[float]]) -> list[tuple[int, float, float]]:
    """For each window: when it starts, how lopsided it is, and how much it cancels."""
    found = []
    for start in range(max(len(seconds) - WINDOW, 0) + 1):
        part = seconds[start:start + WINDOW]
        left, right, shared, differs = (
            10 * log10(sum(second[n] for second in part) / len(part) + 1e-12)
            for n in range(4))
        if max(left, right) > QUIET:
            found.append((start, abs(left - right), differs - shared))
    return found


def find(path: str) -> list[tuple[str, int, int]]:
    """Each problem, and the seconds it covers."""
    found: list[tuple[str, int, int]] = []
    for start, uneven, cancels in windows(levels(path)):
        for name, bad in (("lopsided", uneven >= LOPSIDED),
                          ("cancelling", cancels >= CANCELLING and uneven < LOPSIDED)):
            if not bad:
                continue
            last = next((f for f in reversed(found) if f[0] == name), None)
            if last and start <= last[2]:
                found[found.index(last)] = (name, last[1], start + WINDOW)
            else:
                found.append((name, start, start + WINDOW))
    return found


def score(folder: Path) -> None:
    made = json.loads((folder / "problems.json").read_text())
    with ProcessPoolExecutor(4) as pool:
        results = list(pool.map(find, [str(folder / one["clip"]) for one in made]))
    for problem in ("lopsided", "cancelling"):
        some = [(one, found) for one, found in zip(made, results)
                if one["problem"] == problem]
        hits = [any(f[0] == problem and f[1] < one["end"] and f[2] > one["start"]
                    for f in found) for one, found in some]
        print(f"{problem}: {sum(hits)} of {len(some)} found")
        for (one, found), hit in zip(some, hits):
            if not hit:
                print("  MISSED", one, found)
            for other in found:
                if other[0] != problem:
                    print("  WRONG", one["clip"], other)


if __name__ == "__main__":
    if sys.argv[1] == "--score":
        score(Path(sys.argv[2]))
    else:
        first, last = map(int, sys.argv[2:4]) if len(sys.argv) > 3 else (0, 10 ** 9)
        print([f for f in find(sys.argv[1]) if first <= f[1] and f[2] <= last] or "nothing")
