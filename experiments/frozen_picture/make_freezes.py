"""Cuts 12-second clips from a film and freezes the picture in each one.

    python make_freezes.py FILM FROM TO HOW_MANY SEED FOLDER

FROM and TO are in seconds. Writes the clips and a list of where each freeze is.
"""

import json
import random
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

RATE = 24  # both films
BEFORE = 6  # seconds of video before the freeze
AFTER = 6


def make(film: str, folder: Path, number: int, at: float) -> dict:
    seconds = (0.5, 1, 2)[number % 3]
    jumps = number % 2 == 1
    quality = "low" if number // 2 % 2 else "high"
    first = BEFORE * RATE  # the frame that is held
    extra = round(seconds * RATE)
    filters = [f"fps={RATE}", f"loop=loop={extra}:size=1:start={first}"]
    if jumps:
        filters.append(f"select='not(between(n,{first + extra + 1},{first + 2 * extra}))'")
    filters += [f"setpts=N/{RATE}/TB", "format=yuv420p"]
    name = f"{number:02}.mp4"
    subprocess.run(
        ["ffmpeg", "-v", "error", "-nostdin", "-y", "-ss", f"{at - BEFORE:.3f}",
         "-t", str(BEFORE + AFTER), "-i", film, "-map", "0:v:0",
         "-vf", ",".join(filters), "-c:v", "libx264", "-preset", "veryfast",
         "-crf", "30" if quality == "low" else "17", str(folder / name)], check=True)
    return {"clip": name, "film_time": round(at, 2), "seconds": seconds,
            "jumps": jumps, "quality": quality,
            # The filter counts from one, so the frame before is the one held.
            "start": (first - 1) / RATE, "end": (first + extra) / RATE}


def main() -> None:
    film, start, end, count, seed, folder = sys.argv[1:]
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    chance = random.Random(int(seed))
    times = [chance.uniform(float(start) + BEFORE, float(end) - AFTER)
             for _ in range(int(count))]
    with ThreadPoolExecutor(4) as pool:
        made = list(pool.map(lambda pair: make(film, folder, *pair), enumerate(times)))
    (folder / "freezes.json").write_text(json.dumps(made, indent=1))


if __name__ == "__main__":
    main()
