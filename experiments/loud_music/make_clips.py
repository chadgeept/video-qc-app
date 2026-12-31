"""Makes 12-second clips with sound that is distorted, or loud but clean.

    python make_clips.py SEED FOLDER VIDEO [VIDEO ...]

Writes 60 clips and a list of what is in each one. The picture is plain gray.
"""

import json
import random
import re
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

LENGTH = 12  # seconds
PART = (5, 8)  # where the sound is distorted, if it is only part of the clip
CEILINGS = (0, -0.1, -0.3, -0.5, -1)  # dB, where loud music is made to stop
KINDS = ["all distorted"] * 20 + ["part distorted"] * 20 + ["loud but clean"] * 20


def ffmpeg(*arguments: str) -> str:
    return subprocess.run(
        ["ffmpeg", "-hide_banner", "-nostdin", "-y", *arguments],
        check=True, capture_output=True, text=True, encoding="utf-8").stderr


def highest(video: str, at: float) -> float:
    """The highest point of the sound in this part, in dB."""
    text = ffmpeg("-ss", f"{at:.3f}", "-t", str(LENGTH), "-i", video, "-map", "0:a:0",
                  "-af", "volumedetect", "-f", "null", "-")
    return float(re.search(r"max_volume: (\S+) dB", text)[1])


def pick(chance: random.Random, videos: dict[str, float]) -> tuple[str, float, float]:
    """A part with something to hear in it."""
    while True:
        video = chance.choice(list(videos))
        at = chance.uniform(0, videos[video] - LENGTH)
        peak = highest(video, at)
        if peak > -20:
            return video, at, peak


def make(folder: Path, number: int, kind: str, part: tuple, rate: str) -> dict:
    video, at, peak = part
    over = 18 if number % 2 else 12  # dB past the top, for the distorted ones
    if kind == "all distorted":
        # Whole numbers can't go past the top, so the waves get their tops cut off.
        sound = f"volume={over - peak}dB:precision=float,aformat=s16"
    elif kind == "part distorted":
        first, last = PART
        sound = (f"volume=volume='if(between(t,{first},{last}),{10 ** ((over - peak) / 20)},"
                 f"{10 ** ((-6 - peak) / 20)})':eval=frame:precision=float,aformat=s16")
    else:
        # How music is made loud: a limiter turns the peaks down without cutting them.
        ceiling = CEILINGS[number % len(CEILINGS)]
        sound = (f"volume={over / 2 - peak}dB:precision=float,"
                 f"alimiter=limit={10 ** (ceiling / 20)}:level=0")
    name = f"{number:02}.mp4"
    ffmpeg("-ss", f"{at:.3f}", "-t", str(LENGTH), "-i", video,
           "-f", "lavfi", "-i", f"color=gray:s=160x90:r=24:d={LENGTH}",
           "-map", "1:v", "-map", "0:a:0", "-af", f"{sound},aresample=48000",
           "-ac", "2", "-c:v", "libx264", "-c:a", "aac", "-b:a", rate, str(folder / name))
    return {"clip": name, "kind": kind, "dB": over, "rate": rate}


def length(video: str) -> float:
    return float(subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration",
         "-of", "csv=p=0", video], check=True, capture_output=True, text=True).stdout)


def main() -> None:
    seed, folder, *videos = sys.argv[1:]
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    chance = random.Random(int(seed))
    lengths = {video: length(video) for video in videos}
    lengths = {video: seconds for video, seconds in lengths.items() if seconds > LENGTH + 1}
    jobs = [(number, kind, pick(chance, lengths), chance.choice(["128k", "192k", "320k"]))
            for number, kind in enumerate(KINDS)]
    with ThreadPoolExecutor(4) as pool:
        made = list(pool.map(lambda job: make(folder, *job), jobs))
    (folder / "clips.json").write_text(json.dumps(made, indent=1))


if __name__ == "__main__":
    main()
