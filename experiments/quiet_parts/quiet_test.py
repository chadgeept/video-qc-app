"""Hides quiet parts in new videos, then scores the app with and without the new rule.

    python quiet_test.py prepare FOLDER_OF_VIDEOS NEW_FOLDER
    python quiet_test.py score NEW_FOLDER

See README.md for the rules, which were written first.
"""

import hashlib
import json
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.path.append(str(Path(__file__).parent.parent / "fair_test"))

from fair_test import matches, prepare  # noqa: E402

from video_qc.checks import loudness  # noqa: E402
from video_qc.media.probe import read_media_info  # noqa: E402
from video_qc.media.sound import scan_for_sound  # noqa: E402

HIDDEN = 24
new_rule = loudness._sudden_quiet


def quiet_parts(scan, with_new_rule: bool) -> list:
    """The new rule is the only change since version 0.1.0, so leaving it out gives that."""
    loudness._sudden_quiet = new_rule if with_new_rule else lambda usual, scan: []
    return [f for f in loudness.check_loudness(scan) if f.kind in ("too_quiet", "all_quiet")]


def place(finding) -> str:
    part = finding.section
    return f"{part.start:.1f} to {part.end:.1f} s" if part else "whole video"


def score(folder: Path) -> None:
    text = (folder / "answers.json").read_text(encoding="utf-8")
    print("Fingerprint of the answers:", hashlib.sha256(text.encode()).hexdigest())
    answers = json.loads(text)
    with ThreadPoolExecutor(3) as pool:
        scans = list(pool.map(
            lambda answer: scan_for_sound(read_media_info(folder / answer["video"])), answers))
    found = found_before = total = fine = fine_warned = 0
    for answer, scan in zip(answers, scans):
        before, now = quiet_parts(scan, False), quiet_parts(scan, True)
        hidden = [m for m in answer["mistakes"] if m["problem"] == "too quiet"]
        for mistake in hidden:
            total += 1
            old, new = (any(matches(f, mistake) for f in some) for some in (before, now))
            found_before += old
            found += new
            print(f"{answer['video']}  {'found ' if new else 'MISSED'}  "
                  f"{mistake['start']:.1f} s, {mistake['end'] - mistake['start']:.1f} s long, "
                  f"{mistake['change']:+.0f} dB{'' if old == new else '  (0.1.0 differs)'}")
        extra = [f for f in now if f not in before
                 and not any(matches(f, mistake) for mistake in hidden)]
        for finding in extra:
            print(f"{answer['video']}  new warning, no match  {place(finding)}")
        if not answer["changed"]:
            fine += 1
            fine_warned += bool(extra)
    print(f"\nHidden quiet parts found: {found} of {total}. Version 0.1.0 finds {found_before}. "
          f"{'Passed' if found >= 0.75 * total else 'Failed'}")
    print(f"Unchanged videos with a new warning that matches nothing: {fine_warned} of {fine}. "
          f"{'Passed' if fine_warned <= fine / 8 else 'A person must judge them'}")


if __name__ == "__main__":
    if len(sys.argv) == 4 and sys.argv[1] == "prepare":
        prepare(Path(sys.argv[2]), Path(sys.argv[3]), ["too quiet"] * HIDDEN)
    elif len(sys.argv) == 3 and sys.argv[1] == "score":
        score(Path(sys.argv[2]))
    else:
        raise SystemExit(__doc__)
