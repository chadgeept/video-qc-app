"""Runs the same rules on real videos: one frame a second, each read five ways.

    python read_videos.py <empty folder for frames> <video> [<video> ...]

The frames are deleted as soon as they have been read. The words found are printed:
first with the rules for cards, then only those that also pass the rules below.
"""

import json
import shutil
import subprocess
import sys
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from statistics import median

from make_cards import LOOKS
from score import flagged

READER = Path(__file__).with_name("read_cards.ps1")

STILL = 3  # readings in a row, a second apart, with the word in the same place
MOVE = 0.01  # how far it may move between them, as a part of the picture's size
SHORTEST = 5  # letters. Shorter ones are often initials


def readings(video: Path, folder: Path) -> list[list[dict]]:
    """Return the five readings of each frame, one frame a second."""
    folder.mkdir(parents=True)
    looks = {"same": "null", **LOOKS}
    # Cards were 1920 wide, so make bigger videos match them.
    steps = (f"[0:v:0]fps=1,scale='min(1920,iw)':-2,split={len(looks)}"
             + "".join(f"[in{n}]" for n in range(len(looks))) + ";"
             + ";".join(f"[in{n}]{change}[out{n}]"
                        for n, change in enumerate(looks.values())))
    outputs = []
    for number, name in enumerate(looks):
        outputs += ["-map", f"[out{number}]", "-start_number", "0",
                    str(folder / f"card%03d-{name}.png")]
    try:
        subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-i", str(video),
                        "-filter_complex", steps, *outputs], check=True)
        subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass",
                        "-File", str(READER), str(folder)], check=True)
        frames = defaultdict(list)
        for card in json.loads((folder / "read.json").read_text("utf-8-sig")):
            frames[card["card"][4:7]].append(card)
    finally:
        shutil.rmtree(folder)
    return [frames[name] for name in sorted(frames)]


def places(frame: list[dict]) -> dict[str, tuple[float, float]]:
    """Return where each flagged word is, leaving out those that look like names."""
    found = {}
    for word in flagged(frame):
        same = [wrong for reading in frame for wrong in reading["wrong"] or []
                if wrong and wrong["word"].lower() == word]
        suggestion = same[0]["suggestion"]
        # A name's nearest match is often another name, or two words.
        if len(word) >= SHORTEST and same[0]["everyday"] and " " not in suggestion:
            found[word] = (median(wrong["x"] for wrong in same),
                           median(wrong["y"] for wrong in same))
    return found


def steady_typos(frames: list[list[dict]]) -> set[str]:
    """Return the words that stay still, as titles do and most scenery doesn't."""
    steady, before = set(), {}
    for frame in frames:
        now = {}
        for word, (x, y) in places(frame).items():
            count, old_x, old_y = before.get(word, (0, x, y))
            if abs(x - old_x) > MOVE or abs(y - old_y) > MOVE:
                count = 0
            now[word] = (count + 1, x, y)
            if count + 1 >= STILL:
                steady.add(word)
        before = now
    return steady


def read(video: Path, folder: Path) -> tuple[int, Counter, Counter, set[str]]:
    """Return how many frames were read, every word seen, and the flagged ones."""
    frames = readings(video, folder)
    seen, wrong = Counter(), Counter()
    for frame in frames:
        seen.update({word for card in frame for line in card["lines"] or []
                     for word in line.split()})
        wrong.update(flagged(frame))
    return len(frames), seen, wrong, steady_typos(frames)


def main() -> None:
    folder, videos = Path(sys.argv[1]), [Path(path) for path in sys.argv[2:]]
    with ThreadPoolExecutor(5) as pool:
        results = pool.map(
            lambda job: read(job[1], folder / str(job[0])), enumerate(videos))
        for number, (frames, seen, wrong, steady) in enumerate(results, 1):
            print(f"Video {number}: {frames} frames, {len(seen)} different words, "
                  f"flagged {dict(wrong) or 'nothing'}\n"
                  f"  still, and not like a name: {sorted(steady) or 'nothing'}",
                  flush=True)


if __name__ == "__main__":
    main()
