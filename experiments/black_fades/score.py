"""Counts how many joins the app calls a black flash, with and without the fade rule.

    python score.py FOLDER
"""

import json
import sys
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from pathlib import Path

from video_qc.checks.black import check_black
from video_qc.media.black import scan_for_black

FLASHES = {"gap", "covered_gap"}


def flashes(scan, join: dict) -> bool:
    return any(
        finding.kind in FLASHES and finding.section.start_frame < join["end"]
        and finding.section.end_frame > join["start"] for finding in check_black(scan))


def main() -> None:
    folder = Path(sys.argv[1])
    joins = json.loads((folder / "joins.json").read_text())
    with ThreadPoolExecutor(4) as pool:
        scans = list(pool.map(lambda join: scan_for_black(folder / join["clip"]), joins))
    totals: dict[str, list[int]] = {}
    for join, scan in zip(joins, scans):
        kind = f"fades out: {join['fades_out']}, fades in: {join['fades_in']}"
        old, new = flashes(replace(scan, fades=()), join), flashes(scan, join)
        total = totals.setdefault(kind, [0, 0, 0])
        for place, value in enumerate((1, old, new)):
            total[place] += value
        if old != new and not (join["fades_out"] and join["fades_in"]):
            print("lost:", join)
        if new and join["fades_out"] and join["fades_in"]:
            print("still called a flash:", join)
    for kind, (count, old, new) in totals.items():
        print(f"{kind}: {count} joins, called a flash {old} times before and {new} now")


if __name__ == "__main__":
    main()
