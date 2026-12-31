"""Scores the app's own check.

    python score.py FOLDER          the clips from make_clips.py
    python score.py --films FILE... lists warnings about a missing side
"""

import json
import sys
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from video_qc.checks.sides import check_sides
from video_qc.media.probe import read_media_info
from video_qc.media.sound import scan_for_sound


def missing(path: Path) -> list[tuple[str, float, float]]:
    """Which side the sound is on, and from when to when."""
    return [(f.kind.partition("_")[2], round(f.section.start, 1), round(f.section.end, 1))
            for f in check_sides(scan_for_sound(read_media_info(path)))
            if f.kind.startswith(("only_", "all_"))]


def main() -> None:
    if sys.argv[1] == "--films":
        for number, name in enumerate(sys.argv[2:], 1):
            print(number, missing(Path(name)) or "nothing")
        return
    folder = Path(sys.argv[1])
    clips = json.loads((folder / "clips.json").read_text())
    with ThreadPoolExecutor(4) as pool:
        results = list(pool.map(missing, [folder / clip["clip"] for clip in clips]))
    hits, made, wrong = Counter(), Counter(), 0
    for clip, found in zip(clips, results):
        right = [f for f in found if f[0] == clip["side"]
                 and f[1] < clip["end"] and f[2] > clip["start"]]
        wrong += len(found) - len(right)
        for part in ("all", f"{clip['lasts']} seconds", f"hiss at {clip['hiss']} dB"):
            made[part] += 1
            hits[part] += bool(right)
        if not right:
            print("MISSED", clip)
    for part in made:
        print(f"{part}: {hits[part]} of {made[part]}")
    print("wrong warnings:", wrong)


if __name__ == "__main__":
    main()
