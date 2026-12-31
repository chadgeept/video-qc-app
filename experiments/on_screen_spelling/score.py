"""Decides which words to flag on each card, and counts what was right.

    python score.py practice <folder>
"""

import json
import re
import sys
from collections import defaultdict
from pathlib import Path

import cards

AGREE = 3  # how many of the 5 readings of a card must find the same misspelled word
SHORTEST = 4  # letters. Short words are too easy to misread
FAR = 2  # a typo is at most this many changes away from a real word


def changes(a: str, b: str) -> int:
    """How many letters were added, lost, changed or swapped with the next one."""
    rows = [list(range(len(b) + 1))]
    for i in range(1, len(a) + 1):
        row = [i]
        for j in range(1, len(b) + 1):
            best = min(rows[-1][j] + 1, row[-1] + 1,
                       rows[-1][j - 1] + (a[i - 1] != b[j - 1]))
            if i > 1 and j > 1 and a[i - 1] == b[j - 2] and a[i - 2] == b[j - 1]:
                best = min(best, rows[-2][j - 2] + 1)
            row.append(best)
        rows.append(row)
    return rows[-1][-1]


def looks_like_a_typo(word: str, suggestion: str) -> bool:
    return (len(word) >= SHORTEST and re.fullmatch(r"[a-z]+", word) is not None
            and 0 < changes(word, suggestion) <= FAR)


def flagged(readings: list[dict], agree: int = AGREE) -> set[str]:
    votes = defaultdict(int)
    for reading in readings:
        found = {(wrong["word"].lower(), wrong["suggestion"].lower())
                 for wrong in reading["wrong"] or [] if wrong}
        for word in {word for word, better in found if looks_like_a_typo(word, better)}:
            votes[word] += 1
    return {word for word, count in votes.items() if count >= agree}


def main() -> None:
    chosen = {"practice": cards.PRACTICE, "test": cards.TEST}[sys.argv[1]]
    readings = defaultdict(list)
    for read in json.loads(Path(sys.argv[2], "read.json").read_text("utf-8-sig")):
        readings[int(read["card"][4:7])].append(read)
    assert len(readings) == len(chosen)
    typos = sum(bool(typo) for _, typo in chosen)
    for agree in ((AGREE,) if sys.argv[1] == "test" else (1, 2, 3, 4)):
        found, missed, false = [], [], []
        for number, (words, typo) in enumerate(chosen):
            flags = flagged(readings[number], agree)
            if typo:
                (found if typo.lower() in flags else missed).append(typo)
            if flags - {typo.lower()}:
                false.append((words, sorted(flags - {typo.lower()})))
        clean = [item for item in false if (item[0], "") in chosen]
        print(f"{agree} must agree: {len(found)} of {typos} typos found, "
              f"{len(clean)} of {len(chosen) - typos} correct cards wrongly flagged")
        print("  missed:", ", ".join(missed) or "none")
        print("  wrong flags:", false or "none")


if __name__ == "__main__":
    main()
