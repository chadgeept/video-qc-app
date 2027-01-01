"""Turns the results for many videos into a web page to keep or print.

The page is one file with nothing to load, so it opens without the internet and never
contacts anyone. Names come from students' files, so they are always escaped: a name
with HTML in it must show up as plain words.
"""

from datetime import date
from html import escape

from video_qc import __version__
from video_qc.batch import Result
from video_qc.core.findings import Finding
from video_qc.core.units import clock
from video_qc.scan import Report
from video_qc.ui import wording

STYLE = """
body { font: 16px/1.5 "Segoe UI", system-ui, sans-serif; color: #1c1d26;
       max-width: 760px; margin: 40px auto; padding: 0 20px; }
h1 { font-size: 26px; margin: 0; }
h2 { font-size: 17px; margin: 0; overflow-wrap: anywhere; }
p { margin: 4px 0; }
.soft { color: #555a6e; }
section { border-top: 1px solid #c9ccd8; padding: 14px 0; }
ul { list-style: none; margin: 10px 0 0; padding: 0; }
li { margin: 0 0 12px 18px; break-inside: avoid; }
h2 { break-after: avoid; } ul { break-before: avoid; }
p + section { margin-top: 16px; }
.fix { color: #b3261e; } .check { color: #805300; } .ok { color: #1a6b43; }
.result { font-weight: 600; }
@media print { body { margin: 0; max-width: none; font-size: 11pt; } }
"""


def make_page(title: str, videos: list[tuple[str, Result | None]], on: date,
              skipped: int = 0) -> str:
    """title says which videos these are. A result of None means it wasn't checked.

    skipped is how many other files could be videos, but were not checked.
    """
    results = [wording.batch_result(result) for _, result in videos
               if result is not None]
    failed = sum(isinstance(result, str) for _, result in videos)
    levels = [level for _, level in results]
    headline, words = wording.batch_headline(
        len(videos), len(results), levels.count("fix") - failed,
        levels.count("check"), failed)
    words = words.removesuffix(" Pick a video to see more.")
    facts = [f"Checked on {on:%B} {on.day}, {on.year}"]
    # Everyone's video was checked against the same assignment.
    assignment = next((result.assignment for _, result in videos
                       if result is not None and not isinstance(result, str)), None)
    if assignment:
        facts.append(f"Assignment: {assignment.name} ({wording.summary(assignment)})")
    # A newer version can find more, so two reports on one video can differ.
    facts.append(f"Made with Video QC {__version__}")
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta http-equiv="Content-Security-Policy"
 content="default-src 'none'; style-src 'unsafe-inline'">
<meta name="viewport" content="width=device-width">
<title>{escape(title)}</title>
<style>{STYLE}</style>
</head>
<body>
<h1>{escape(title)}</h1>
{"".join(f'<p class="soft">{escape(fact)}</p>' for fact in facts)}
<p><strong>{escape(headline)}.</strong> {escape(words)}</p>
{f"<p>{escape(wording.skipped_files(skipped, in_app=False))}</p>" if skipped else ""}
<p class="soft">Video QC can't catch everything, and some of these may be on purpose.</p>
{"".join(_video(name, result) for name, result in videos)}
</body>
</html>
"""


def _video(name: str, result: Result | None) -> str:
    words, level = ("Not checked", "soft") if result is None else (
        wording.batch_result(result))
    cards = [] if result is None or isinstance(result, str) else (
        wording.problems(result))
    listed = "".join(map(_problem, cards))
    more = "" if result is None or isinstance(result, str) else (
        _short("Good to know", result.notes, result)
        + _short("Dismissed by the person who checked", result.set_aside, result))
    return (f'<section><h2>{escape(name)}</h2><p class="result {level}">'
            f'{escape(words)}</p>{f"<ul>{listed}</ul>" if listed else ""}{more}'
            '</section>\n')


def _short(heading: str, findings: list[Finding], report: Report) -> str:
    """One line, for things that nobody has to act on."""
    cards = wording.describe_all(findings, report.info)
    if not cards:
        return ""
    listed = ", ".join(f"{card.title} ({', '.join(map(clock, card.places))})"
                       if card.places else card.title for card in cards)
    return f'<p class="soft">{escape(heading)}: {escape(listed)}.</p>'


def _problem(card: wording.Card) -> str:
    at = f"{card.at} " if len(card.places) == 1 else ""
    times = f" It happens at {', '.join(map(clock, card.places))}." if (
        len(card.places) > 1) else ""
    return (f'<li><strong>{at}{escape(card.title)}</strong> '
            f'<span class="{card.level}">{escape(wording.LEVELS[card.level])}</span>'
            f"<p>{escape(card.why)}{times} {escape(card.how)}</p></li>")
