"""Decides which black sections matter.

The mistake we most want to catch is a gap between two clips that don't quite
meet, which shows as a few frames of black.
"""

from video_qc.core.findings import Finding, Outcome, Section
from video_qc.media.black import FLASH_FRAMES, BlackScan

NAME = "Black frames"


def check_black(scan: BlackScan) -> list[Finding]:
    """Likely gaps come first, then longer black, then notes."""
    flashes, longer, notes = [], [], []
    for section in scan.fully:
        at_start = section.start_frame == 0
        at_end = section.end_frame == scan.frame_count
        if at_start and at_end:
            longer.append(_review("all_black", "the whole video is black", section))
        elif at_start:
            notes.append(_note("black_at_start", "black at the start", section))
        elif at_end:
            notes.append(_note("black_at_end", "black at the end", section))
        elif section in scan.fades:
            notes.append(_note("black_fade", "short fade through black", section))
        elif section.frames <= FLASH_FRAMES:
            flashes.append(_review(
                "gap", "flash of black, likely a gap between clips", section
            ))
        else:
            longer.append(_review(
                "long_black", "black mid-video, possibly a planned fade", section
            ))

    flashes += [
        _review(
            "covered_gap",
            "flash of black behind a caption or logo, likely a gap",
            section,
        )
        for section in scan.mostly
        if _is_covered_flash(section, scan)
    ]
    flashes.sort(key=lambda finding: finding.section.start_frame)

    if scan.had_errors:
        longer.append(_review(
            "unreadable_part",
            "FFmpeg had trouble reading part of this video, so watch it through",
        ))
    return flashes + longer + notes


def _is_covered_flash(section: Section, scan: BlackScan) -> bool:
    """True for a sudden, short, mostly black flash we haven't already reported."""
    if section.start_frame == 0 or section.end_frame == scan.frame_count:
        return False
    if any(_overlap(section, other) for other in scan.fully):
        return False
    # If the picture stays at least half black for longer than a flash, this is
    # a dark scene and not a gap.
    return any(
        _overlap(section, other) and other.frames <= FLASH_FRAMES
        for other in scan.half
    )


def _overlap(a: Section, b: Section) -> bool:
    return a.start_frame < b.end_frame and b.start_frame < a.end_frame


def _review(kind: str, message: str, section: Section | None = None) -> Finding:
    return Finding(NAME, kind, Outcome.REVIEW, message, section)


def _note(kind: str, message: str, section: Section) -> Finding:
    return Finding(NAME, kind, Outcome.PASS, message, section)
