"""Makes 30-second sound clips with one side turned down, or upside down.

    python make_problems.py FILM FROM TO HOW_MANY SEED FOLDER

FROM and TO are in seconds. Half of the clips get each problem.
"""

import json
import random
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

LENGTH = 30
DOWN = 14  # dB


def make(film: str, folder: Path, number: int, at: float) -> dict:
    problem = ("lopsided", "cancelling")[number % 2]
    whole = number // 2 % 2 == 1
    side = number // 4 % 2  # 0 is left
    start, end = (0, LENGTH) if whole else (9, 21)
    change = "-1" if problem == "cancelling" else f"{10 ** (-DOWN / 20):.4f}"
    now = f"if(between(t,{start},{end}),{change},1)"
    left, right = (now, "1") if side == 0 else ("1", now)
    name = f"{number:02}.m4a"
    subprocess.run(
        ["ffmpeg", "-v", "error", "-nostdin", "-y", "-ss", f"{at:.2f}", "-t", str(LENGTH),
         "-i", film, "-map", "0:a:0", "-af",
         "aformat=channel_layouts=stereo:sample_fmts=fltp,asetpts=PTS-STARTPTS,"
         f"aeval='val(0)*{left}|val(1)*{right}',"
         "aformat=channel_layouts=stereo",
         "-c:a", "aac", "-b:a", "160k", str(folder / name)], check=True)
    return {"clip": name, "film_time": at, "problem": problem, "start": start, "end": end}


def main() -> None:
    film, start, end, count, seed, folder = sys.argv[1:]
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    chance = random.Random(int(seed))
    times = [round(chance.uniform(float(start), float(end) - LENGTH), 2)
             for _ in range(int(count))]
    with ThreadPoolExecutor(4) as pool:
        made = list(pool.map(lambda pair: make(film, folder, *pair), enumerate(times)))
    (folder / "problems.json").write_text(json.dumps(made, indent=1))


if __name__ == "__main__":
    main()
