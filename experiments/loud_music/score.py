"""Counts the clips that get a warning about loud sound, for each limit in dB.

    python score.py FOLDER LIMIT [LIMIT ...]
"""

import json
import sys
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from video_qc.checks import loudness
from video_qc.media.probe import read_media_info
from video_qc.media.sound import scan_for_sound


def main() -> None:
    folder = Path(sys.argv[1])
    clips = json.loads((folder / "clips.json").read_text())
    with ThreadPoolExecutor(4) as pool:
        scans = list(pool.map(
            lambda clip: scan_for_sound(read_media_info(folder / clip["clip"])), clips))
    total = Counter(clip["kind"] for clip in clips)
    for limit in map(float, sys.argv[2:]):
        loudness.TOP = limit
        warned = Counter(
            clip["kind"] for clip, scan in zip(clips, scans)
            if any(finding.kind in ("distorted", "too_loud")
                   for finding in loudness.check_loudness(scan)))
        print(f"{limit:5} dB:", ", ".join(
            f"{kind} {warned[kind]} of {count}" for kind, count in total.items()))


if __name__ == "__main__":
    main()
