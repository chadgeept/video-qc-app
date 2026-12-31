"""Joins two parts of a video with a little black between them, with or without fades.

    python make_joins.py SEED FOLDER VIDEO [VIDEO ...]

Writes 80 short clips and a list of what is in each one.
"""

import json
import random
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

RATE = 24
SIDE = 48  # frames of video on each side of the black
# Whether the picture fades out before the black, and fades in after it.
KINDS = [(False, False)] * 40 + [(True, False)] * 10 + [(False, True)] * 10 + (
    [(True, True)] * 20)


def length(video: str) -> float:
    return float(subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration",
         "-of", "csv=p=0", video], check=True, capture_output=True, text=True).stdout)


def make(folder: Path, number: int, plan: dict) -> dict:
    video, times, black, fade = (plan[key] for key in ("video", "times", "black", "fade"))
    same = (f"fps={RATE},scale=640:360,setsar=1,format=yuv420p,trim=end_frame={SIDE},"
            "setpts=PTS-STARTPTS")
    out = f",fade=out:{SIDE - fade}:{fade}" if plan["fades_out"] else ""
    back = f",fade=in:0:{fade}" if plan["fades_in"] else ""
    graph = (f"[0:v:0]{same}{out}[a];[1:v:0]{same}{back}[c];"
             f"color=black:s=640x360:r={RATE},setsar=1,format=yuv420p,"
             f"trim=end_frame={black}[b];[a][b][c]concat=n=3")
    name = f"{number:02}.mp4"
    subprocess.run(
        ["ffmpeg", "-v", "error", "-nostdin", "-y",
         "-ss", f"{times[0]:.3f}", "-t", "3", "-i", video,
         "-ss", f"{times[1]:.3f}", "-t", "3", "-i", video,
         "-filter_complex", graph, "-c:v", "libx264", "-preset", "veryfast",
         "-crf", "30" if number % 2 else "17", str(folder / name)], check=True)
    # No video names in the list, only which one it was.
    return {"clip": name, "start": SIDE, "end": SIDE + black, "fade": fade,
            "fades_out": plan["fades_out"], "fades_in": plan["fades_in"]}


def main() -> None:
    seed, folder, *videos = sys.argv[1:]
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    chance = random.Random(int(seed))
    lengths = {video: length(video) for video in videos}
    plans = []
    for number, (fades_out, fades_in) in enumerate(KINDS):
        video = videos[number % len(videos)]
        plans.append({
            "video": video, "fades_out": fades_out, "fades_in": fades_in,
            "times": [chance.uniform(2, lengths[video] - 5) for _ in range(2)],
            "black": chance.randint(1, 3), "fade": chance.randint(6, 24)})
    with ThreadPoolExecutor(4) as pool:
        made = list(pool.map(lambda pair: make(folder, *pair), enumerate(plans)))
    (folder / "joins.json").write_text(json.dumps(made, indent=1))


if __name__ == "__main__":
    main()
