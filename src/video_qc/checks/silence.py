"""Decides which silences matter.

We look for sound that is missing altogether, such as a muted track or a gap
between two sound clips, and not for moments that are only quiet.
"""

from video_qc.core.findings import Finding, Outcome, Section
from video_qc.media.sound import SoundScan

NAME = "Silence"

# Sound files are cut into small blocks, so "the end" is not exact.
NEARLY = 0.1  # seconds

# A short silence at the start or end is normal. A long one can mean that the
# music ran out or a clip is missing.
LONG = 5.0  # seconds


def check_silence(scan: SoundScan) -> list[Finding]:
    """Silence mid-video comes first, then notes."""
    if not scan.has_track:
        return [_review("no_sound", "there is no sound track")]

    problems, notes = [], []
    for section in scan.silent:
        at_start = section.start <= NEARLY
        at_end = section.end >= scan.duration - NEARLY
        if at_start and at_end:
            problems.append(_review("all_silent", "the whole video is silent", section))
        elif at_start:
            _edge("silent_at_start", "silence at the start", section, problems, notes)
        elif at_end:
            _edge("silent_at_end", "silence at the end", section, problems, notes)
        else:
            problems.append(_review(
                "silence", "silence mid-video, possibly missing sound", section
            ))
    if scan.had_errors:
        problems.append(_review(
            "unreadable_sound",
            "FFmpeg had trouble reading the sound, so listen all the way through",
        ))
    return problems + notes


def _edge(kind, message, section, problems, notes) -> None:
    if section.end - section.start >= LONG:
        problems.append(_review(kind, message, section))
    else:
        notes.append(_note(kind, message, section))


def _review(kind: str, message: str, section: Section | None = None) -> Finding:
    return Finding(NAME, kind, Outcome.REVIEW, message, section)


def _note(kind: str, message: str, section: Section) -> Finding:
    return Finding(NAME, kind, Outcome.PASS, message, section)
