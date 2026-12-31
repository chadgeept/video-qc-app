"""The shared format that every check uses to report what it found."""

from dataclasses import dataclass
from enum import Enum


class Outcome(Enum):
    PASS = "PASS"
    REVIEW = "REVIEW"
    FAIL = "FAIL"


@dataclass(frozen=True)
class Section:
    """A stretch of video. The end is the first frame after it."""

    start_frame: int
    end_frame: int
    start: float  # seconds
    end: float

    @property
    def frames(self) -> int:
        return self.end_frame - self.start_frame


@dataclass(frozen=True)
class Finding:
    """One thing a check noticed. A PASS finding is only a note."""

    check: str
    kind: str  # a short, fixed name, so the window can pick its own words
    outcome: Outcome
    message: str
    section: Section | None = None  # None when it isn't about one place


def overall(results) -> Outcome:
    """The worst result decides. Works on anything that has an outcome."""
    outcomes = {result.outcome for result in results}
    for outcome in (Outcome.FAIL, Outcome.REVIEW):
        if outcome in outcomes:
            return outcome
    return Outcome.PASS
