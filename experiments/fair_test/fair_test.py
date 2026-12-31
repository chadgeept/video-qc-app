"""Adds hidden mistakes to finished videos, then scores the app against them.

    python fair_test.py prepare FOLDER_OF_VIDEOS NEW_FOLDER
    python fair_test.py score NEW_FOLDER

See README.md for the rules, which were written first. Only video numbers are printed,
because file names can have people's names in them.
"""

import csv
import hashlib
import json
import math
import random
import statistics
import subprocess
import sys
from array import array
from fractions import Fraction
from pathlib import Path

from video_qc.batch import check_one, find_videos
from video_qc.ui.wording import problems

COUNTS_AS = {
    "black flash": {"gap", "covered_gap", "long_black"},
    "no sound": {"silence", "silent_at_start", "silent_at_end", "all_silent", "no_sound"},
    "left only": {"only_left", "all_left"},
    "right only": {"only_right", "all_right"},
    "too loud": {"too_loud", "distorted"},
    "too quiet": {"too_quiet", "all_quiet"},
}
KINDS = ("black flash", "no sound", "one side", "too loud", "too quiet")
PER_VIDEO = 2.5  # mistakes, on average: 20 for 16 videos, because half get none
SLACK = 2.0  # seconds
APART = 6.0  # seconds between mistakes, and from each end
STEP = 0.5  # seconds for each reading of how loud or bright it is
RATE = 8000


def run(*command) -> bytes:
    return subprocess.run([str(part) for part in command], check=True,
                          stdin=subprocess.DEVNULL, stdout=subprocess.PIPE).stdout


def details(path: Path) -> tuple[float, Fraction]:
    found = json.loads(run(
        "ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
        "stream=avg_frame_rate:format=duration", "-of", "json", path))
    return float(found["format"]["duration"]), Fraction(found["streams"][0]["avg_frame_rate"])


def loudness(path: Path) -> list[tuple[float, float]]:
    """How loud the left and right are, in dB, for each step."""
    samples = array("h", run("ffmpeg", "-v", "error", "-i", path, "-map", "0:a:0", "-ac", 2,
                             "-ar", RATE, "-f", "s16le", "-"))
    size = int(RATE * STEP) * 2

    def level(part) -> float:
        power = sum(value * value for value in part) / max(len(part), 1)
        return 10 * math.log10(power / 32768 ** 2 + 1e-10)
    return [(level(samples[at:at + size:2]), level(samples[at + 1:at + size:2]))
            for at in range(0, len(samples) - size + 1, size)]


def brightness(path: Path) -> bytes:
    """The average brightness, from 0 to 255, for each step."""
    return run("ffmpeg", "-v", "error", "-i", path, "-map", "0:v:0", "-vf",
               f"fps={1 / STEP},scale=1:1:flags=area,format=gray", "-f", "rawvideo", "-")


def noticeable(kind: str, start: float, end: float, loud, bright) -> bool:
    steps = slice(int(start / STEP), int(end / STEP) + 1)
    if kind == "black flash":
        return min(bright[max(steps.start - 1, 0):steps.stop + 1], default=0) > 40
    usual = statistics.median([max(pair) for pair in loud if max(pair) > -50] or [0])
    here = [min(pair) > usual - 10 for pair in loud[steps]]
    return bool(here) and sum(here) >= 0.8 * len(here)


def choose(kind: str, taken: list, length: float, rate: Fraction, loud, bright, chance):
    """A place and size for one mistake, or None if there is no room."""
    for _ in range(400):
        lasts, change = {
            "black flash": (chance.randint(1, 4) / float(rate), 0),
            "no sound": (chance.uniform(1.5, 4), 0),
            "one side": (chance.uniform(3, 12), 0),
            "too loud": (chance.uniform(2, 6), chance.uniform(12, 18)),
            "too quiet": (chance.uniform(6, 15), -chance.uniform(14, 24)),
        }[kind]
        if length < lasts + 2 * APART:
            continue
        start = round(chance.uniform(APART, length - APART - lasts) * rate) / float(rate)
        if (all(start > other["end"] + APART or start + lasts < other["start"] - APART
                for other in taken)
                and noticeable(kind, start, start + lasts, loud, bright)):
            name = chance.choice(("left only", "right only")) if kind == "one side" else kind
            return {"problem": name, "start": start, "end": start + lasts, "change": change}
    return None


def save(path: Path, to: Path, mistakes: list, rate: Fraction) -> None:
    half = 0.5 / float(rate)
    black = "+".join(f"gte(t,{m['start'] - half:.5f})*lt(t,{m['end'] - half:.5f})"
                     for m in mistakes if m["problem"] == "black flash") or "0"
    left = right = "1"
    for m in mistakes:
        gain = 10 ** (m["change"] / 20) if m["change"] else 0
        now = f"between(t,{m['start']:.4f},{m['end']:.4f})"
        if m["problem"] in ("no sound", "too loud", "too quiet", "right only"):
            left = f"if({now},{gain:.4f},{left})"
        if m["problem"] in ("no sound", "too loud", "too quiet", "left only"):
            right = f"if({now},{gain:.4f},{right})"
    run("ffmpeg", "-v", "error", "-y", "-i", path, "-map", "0:v:0", "-map", "0:a:0",
        "-map_metadata", -1, "-map_chapters", -1, "-vf",
        "scale=w='min(1920,iw)':h='min(1920,ih)':force_original_aspect_ratio=decrease:"
        f"force_divisible_by=2,drawbox=c=black:t=fill:enable='{black}',format=yuv420p",
        "-af", "aformat=channel_layouts=stereo:sample_fmts=fltp,asetpts=PTS-STARTPTS,"
        f"aeval='clip(val(0)*{left},-1,1)|clip(val(1)*{right},-1,1)':c=same",
        "-c:v", "libx264", "-preset", "veryfast", "-crf", 18, "-c:a", "aac", "-b:a", "192k", to)


def read_notes(folder: Path) -> dict[str, list]:
    notes: dict[str, list] = {}
    if (folder / "notes.csv").exists():
        with open(folder / "notes.csv", encoding="utf-8-sig", newline="") as file:
            for row in csv.DictReader(file, skipinitialspace=True):
                if row["problem"] not in (*COUNTS_AS, "other"):
                    raise SystemExit(f"Not a problem in the list: {row['problem']}")
                notes.setdefault(row["video"], []).append({
                    "problem": row["problem"], "start": float(row["start"]),
                    "end": float(row["end"]), "noted": True})
    return notes


def prepare(source: Path, folder: Path, wanted: list[str] | None = None) -> None:
    """Hide mistakes in half of the videos: all kinds, unless wanted lists others."""
    videos = find_videos([source])
    if len(videos) < 8:
        raise SystemExit(f"This needs at least 8 videos, and found {len(videos)}.")
    notes = read_notes(source)
    if unknown := set(notes) - {name for _, name in videos}:
        raise SystemExit(f"notes.csv names {len(unknown)} videos that are not there.")
    folder.mkdir(parents=True)  # never over an older test
    chance = random.SystemRandom()
    chance.shuffle(videos)
    changed = set(chance.sample(range(len(videos)), len(videos) // 2))
    wanted = wanted or [
        KINDS[n % len(KINDS)] for n in range(round(len(changed) * PER_VIDEO))]
    chance.shuffle(wanted)
    facts = {n: (*details(videos[n][0]), loudness(videos[n][0]), brightness(videos[n][0]))
             for n in changed}
    answers = [{"video": f"{n + 1:02}.mp4", "name": name, "changed": n in changed,
                "mistakes": list(notes.get(name, []))} for n, (_, name) in enumerate(videos)]
    left_out = 0
    for kind in wanted:
        # The emptiest video first, so that they are spread out.
        for n in sorted(changed, key=lambda n: (len(answers[n]["mistakes"]), chance.random())):
            if made := choose(kind, answers[n]["mistakes"], *facts[n], chance):
                answers[n]["mistakes"].append(made)
                break
        else:
            left_out += 1
    for n, (path, _) in enumerate(videos):
        added = [m for m in answers[n]["mistakes"] if not m.get("noted")]
        save(path, folder / answers[n]["video"], added, details(path)[1])
        print(f"Saved {n + 1} of {len(videos)}")
    text = json.dumps(answers, indent=1)
    (folder / "answers.json").write_text(text, encoding="utf-8")
    print(f"Ready. {len(wanted) - left_out} mistakes added, and {left_out} had no room.")
    print("Fingerprint of the answers:", hashlib.sha256(text.encode()).hexdigest())


def matches(finding, mistake: dict) -> bool:
    """The right kind, in the right place. Findings about the whole video have no place."""
    if finding.kind not in COUNTS_AS.get(mistake["problem"], ()):
        return False
    place = finding.section
    return place is None or (place.start < mistake["end"] + SLACK
                             and place.end > mistake["start"] - SLACK)


def mark(cards, mistakes: list) -> tuple[list[bool], list[bool]]:
    """Which mistakes were found, and which cards were right."""
    findings = [finding for card in cards for finding in card.findings]
    found = [any(matches(finding, mistake) for finding in findings) for mistake in mistakes]
    right = [any(matches(finding, mistake) for finding in card.findings for mistake in mistakes)
             for card in cards]
    return found, right


def score(folder: Path) -> None:
    text = (folder / "answers.json").read_text(encoding="utf-8")
    print("Fingerprint of the answers:", hashlib.sha256(text.encode()).hexdigest())
    totals = {kind: [0, 0] for kind in COUNTS_AS}
    warnings = right_ones = fine = fine_warned = 0
    for answer in json.loads(text):
        report = check_one(folder / answer["video"])
        if isinstance(report, str):
            raise SystemExit(f"{answer['video']} could not be checked: {report}")
        cards = problems(report)
        scored = [m for m in answer["mistakes"] if m["problem"] in COUNTS_AS]
        found, right = mark(cards, scored)
        for mistake, was_found in zip(scored, found):
            totals[mistake["problem"]][0] += was_found
            totals[mistake["problem"]][1] += 1
            size = f", {mistake['change']:+.0f} dB" if mistake.get("change") else ""
            print(f"{answer['video']}  {'found ' if was_found else 'MISSED'}  "
                  f"{mistake['problem']} at {mistake['start']:.1f} s, "
                  f"{mistake['end'] - mistake['start']:.2f} s long{size}")
        for card, was_right in zip(cards, right):
            if not was_right:
                places = ", ".join(f"{place:.1f} s" for place in card.places) or "whole video"
                print(f"{answer['video']}  no match  {card.title}: {places}")
        warnings += len(cards)
        right_ones += sum(right)
        if not answer["changed"]:
            fine += 1
            fine_warned += not all(right)
    print()
    for kind, (found, total) in totals.items():
        print(f"{kind:12} {found} of {total}")
    found, total = (sum(pair[n] for pair in totals.values()) for n in (0, 1))
    for name, good, words in (
        ("Mistakes found", found >= 0.85 * total, f"{found} of {total}"),
        ("Warnings right", right_ones >= 0.75 * warnings, f"{right_ones} of {warnings}"),
        ("Unchanged videos warned", fine_warned <= 0.25 * fine, f"{fine_warned} of {fine}"),
    ):
        print(f"{name}: {words}. {'Passed' if good else 'Failed'}")


if __name__ == "__main__":
    if len(sys.argv) == 4 and sys.argv[1] == "prepare":
        prepare(Path(sys.argv[2]), Path(sys.argv[3]))
    elif len(sys.argv) == 3 and sys.argv[1] == "score":
        score(Path(sys.argv[2]))
    else:
        raise SystemExit(__doc__)
