"""Saves how loud each test video is over time, and nothing else about it.

    python collect.py FAIR_TEST_FOLDER READINGS.json

There is no sound, picture or file name in the result, only numbers. Only use it after the fair
test has been scored, because it includes the answers.
"""

import json
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from video_qc.media.probe import read_media_info
from video_qc.media.sound import scan_for_sound


def readings(folder: Path, answer: dict) -> dict:
    scan = scan_for_sound(read_media_info(folder / answer["video"]))
    return {
        "video": answer["video"],
        "changed": answer["changed"],
        "mistakes": [{key: mistake[key] for key in ("problem", "start", "end", "change")
                      if key in mistake} for mistake in answer["mistakes"]],
        "duration": scan.duration,
        "average": scan.average,
        "loudness": [round(max(level, -120), 1) for level in scan.loudness],
        "peaks": [round(max(level, -120), 1) for level in scan.peaks],
        "silent": [[round(part.start, 2), round(part.end, 2)] for part in scan.silent],
    }


def main() -> None:
    if len(sys.argv) != 3:
        raise SystemExit(__doc__)
    folder, to = map(Path, sys.argv[1:])
    answers = json.loads((folder / "answers.json").read_text(encoding="utf-8"))
    with ThreadPoolExecutor(3) as pool:
        found = list(pool.map(lambda answer: readings(folder, answer), answers))
    to.write_text(json.dumps(found, separators=(",", ":")), encoding="utf-8")
    print(f"Saved the loudness of {len(found)} videos, {to.stat().st_size // 1000} KB")


if __name__ == "__main__":
    main()
