"""Lets a person judge the warnings that matched nothing in the answers.

    python review.py page RESULT.txt FOLDER       makes review.html, next to the test videos
    python review.py count RESULT.txt ANSWERS.txt

RESULT.txt is what "fair_test.py score" printed. The page plays the test videos from the same
folder, sends nothing anywhere, and only shows video numbers.
"""

import json
import re
import sys
from collections import Counter
from pathlib import Path

LINE = re.compile(r"^(\d+)\.mp4  no match  (.+?): (.+)$")
RIGHT = re.compile(r"^Warnings right: (\d+) of (\d+)", re.MULTILINE)
CHOICES = ("Real mistake", "On purpose", "Wrong", "Not sure")


def moments(result: str) -> list[dict]:
    """Warnings to judge. The same one, in versions of the same film, comes only once."""
    found: list[dict] = []
    for line in result.splitlines():
        if not (match := LINE.match(line.strip())):
            continue
        video, title, where = match.groups()
        places = [float(place) for place in re.findall(r"([\d.]+) s", where)]
        for other in found:
            shared = set(places) & set(other["places"])
            if title == other["title"] and shared and (
                    len(shared) == min(len(places), len(other["places"]))):
                other["videos"].append(video)
                if len(places) > len(other["places"]):
                    other["places"], other["play"] = places, video
                break
        else:
            found.append({"title": title, "places": places, "videos": [video], "play": video})
    for number, moment in enumerate(found, 1):
        moment["number"] = number
    return found


def count(result: str, answers: str) -> list[str]:
    """The score after a person has judged. Every warning needs an answer."""
    given = dict(re.findall(r"^(\d+): (.+?)\s*$", answers, re.MULTILINE))
    tally = Counter()
    for moment in moments(result):
        answer = given.get(str(moment["number"]))
        if answer not in CHOICES:
            raise SystemExit(f"Number {moment['number']} has no answer.")
        tally[answer] += len(moment["videos"])
    right, total = map(int, RIGHT.search(result).groups())
    if right + tally.total() != total:
        raise SystemExit("The warnings don't add up to the total in the result.")
    return [f"{choice}: {tally[choice]}" for choice in CHOICES] + [
        f"Warnings right before judging: {right} of {total}",
        f"Warnings right after judging: {right + tally['Real mistake']} of {total}"]


def make_page(result: str) -> str:
    template = Path(__file__).with_name("review_template.html").read_text(encoding="utf-8")
    return (template.replace("/*MOMENTS*/[]", json.dumps(moments(result)))
            .replace("/*CHOICES*/[]", json.dumps(CHOICES)))


def main() -> None:
    if len(sys.argv) != 4 or sys.argv[1] not in ("page", "count"):
        raise SystemExit(__doc__)
    result = Path(sys.argv[2]).read_text(encoding="utf-8")
    if sys.argv[1] == "count":
        print("\n".join(count(result, Path(sys.argv[3]).read_text(encoding="utf-8"))))
        return
    folder = Path(sys.argv[3])
    listed = moments(result)
    if missing := {m["play"] for m in listed if not (folder / f"{m['play']}.mp4").exists()}:
        raise SystemExit(f"{len(missing)} test videos are not in that folder.")
    page = folder / "review.html"
    page.write_text(make_page(result), encoding="utf-8")
    print(f"{len(listed)} moments to judge. Open {page}")


if __name__ == "__main__":
    main()
