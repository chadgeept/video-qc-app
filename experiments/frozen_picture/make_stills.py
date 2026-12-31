"""Makes clips with a picture that is still on purpose. None should be reported.

    python make_stills.py FILM FROM TO HOW_MANY SEED FOLDER

Each clip goes from a moving shot to a photo or a title card and on to another moving
shot, with a cut, a dissolve or a fade through black.
"""

import random
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

JOINS = ("cut", "dissolve", "fadeblack")
KINDS = ("photo", "title")
SIZE = "1280:534"


def make(film: str, folder: Path, number: int, times: list[float]) -> None:
    join, kind = JOINS[number % 3], KINDS[number // 3 % 2]
    length = 0.05 if join == "cut" else (0.5, 1)[number // 6 % 2]
    style = "fade" if join in ("cut", "dissolve") else "fadeblack"
    same = "setsar=1,fps=24,format=yuv420p,settb=1/24"
    still = (["-ss", str(times[1]), "-i", film] if kind == "photo" else
             ["-f", "lavfi", "-i", "testsrc=s=1280x534:r=24:d=1"])
    # A title card is drawn as pale blocks on a dark background, which needs no font.
    card = ("drawbox=t=fill:c=0x101820,drawbox=x=400:y=220:w=480:h=40:t=fill:c=white,"
            "drawbox=x=480:y=290:w=320:h=20:t=fill:c=gray," if kind == "title" else "")
    graph = (
        f"[0:v]trim=duration=4,setpts=PTS-STARTPTS,scale={SIZE},{same}[a];"
        f"[1:v]trim=end_frame=1,{card}scale={SIZE},loop=loop=71:size=1,"
        f"setpts=N/24/TB,{same}[b];"
        f"[2:v]trim=duration=4,setpts=PTS-STARTPTS,scale={SIZE},{same}[c];"
        f"[a][b]xfade=transition={style}:duration={length}:offset={4 - length}[ab];"
        f"[ab][c]xfade=transition={style}:duration={length}:offset={7 - 2 * length}")
    subprocess.run(
        ["ffmpeg", "-v", "error", "-nostdin", "-y", "-ss", str(times[0]), "-i", film,
         *still, "-ss", str(times[2]), "-i", film, "-filter_complex", graph,
         "-c:v", "libx264", "-preset", "veryfast", "-crf", "17" if number % 2 else "28",
         str(folder / f"{number:02}-{kind}-{join}-{length}.mp4")], check=True)


def main() -> None:
    film, start, end, count, seed, folder = sys.argv[1:]
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    chance = random.Random(int(seed))
    times = [[round(chance.uniform(float(start), float(end) - 5), 2) for _ in range(3)]
             for _ in range(int(count))]
    with ThreadPoolExecutor(4) as pool:
        list(pool.map(lambda pair: make(film, folder, *pair), enumerate(times)))


if __name__ == "__main__":
    main()
