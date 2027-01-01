"""The scan manager: runs every check on one video and collects the results."""

from collections.abc import Callable, Iterable
from dataclasses import dataclass, replace
from fractions import Fraction
from pathlib import Path

from video_qc.checks.bars import bars_on, check_bars
from video_qc.checks.black import check_black
from video_qc.checks.ending import check_ending
from video_qc.checks.loudness import check_loudness
from video_qc.checks.sides import check_sides
from video_qc.checks.silence import LONG, check_silence
from video_qc.core.assignment import Assignment
from video_qc.core.findings import Finding, Outcome
from video_qc.core.specs import Measured, SpecResult, compare_specs
from video_qc.media.black import scan_for_black
from video_qc.media.probe import MediaInfo, read_media_info
from video_qc.media.sound import scan_for_sound

# Listening is much quicker than looking at every frame.
SOUND_SHARE = 0.1

# Findings that say the same thing as part of an assignment.
SAME_AS = {
    "Sound": {"no_sound"},
    "Loudness": {"all_quiet"},
    "Black bars": {"border", "uneven_bars", "bars_top", "bars_sides"},
}


@dataclass(frozen=True)
class Report:
    info: MediaInfo
    findings: tuple[Finding, ...]
    assignment: Assignment | None = None
    specs: tuple[SpecResult, ...] = ()  # one for each thing the assignment asks for
    measured: Measured = Measured()
    # What a person looked at and said is fine. Only kept while the app is open.
    dismissed: frozenset[Finding] = frozenset()

    @property
    def to_review(self) -> list[Finding]:
        """In the order a student meets them, moving along the timeline."""
        return _in_order(f for f in self.findings if f.outcome is not Outcome.PASS
                         and f not in self.dismissed)

    @property
    def set_aside(self) -> list[Finding]:
        return _in_order(f for f in self.findings if f in self.dismissed)

    def dismiss(self, findings: Iterable[Finding]) -> "Report":
        return replace(self, dismissed=self.dismissed.union(findings))

    def restore(self, findings: Iterable[Finding]) -> "Report":
        return replace(self, dismissed=self.dismissed.difference(findings))

    @property
    def unmet(self) -> list[SpecResult]:
        return [s for s in self.specs if s.outcome is not Outcome.PASS]

    @property
    def met(self) -> list[SpecResult]:
        return [s for s in self.specs if s.outcome is Outcome.PASS]

    @property
    def notes(self) -> list[Finding]:
        return [f for f in self.findings if f.outcome is Outcome.PASS]


def _in_order(findings: Iterable[Finding]) -> list[Finding]:
    return sorted(findings, key=lambda f: f.section.start if f.section else 0.0)


def _on_a_frame(finding: Finding, rate: Fraction | None) -> Finding:
    """Make the time match the timecode, or a list could say 0:11 for 00:00:12:00.

    This comes last, because the checks need the exact times.
    """
    place = finding.section
    if place is None or not rate:
        return finding
    return replace(finding, section=replace(
        place, start=float(place.start_frame / rate), end=float(place.end_frame / rate)))


def check_video(
    path: str | Path,
    on_progress: Callable[[float], None] = lambda fraction: None,
    should_stop: Callable[[], bool] = lambda: False,
    assignment: Assignment | None = None,
) -> Report:
    """Check one video. on_progress is given a number from 0 to 1."""
    info = read_media_info(path, should_stop)
    findings, measured = scan(info, on_progress, should_stop)
    specs = compare_specs(info, assignment.expected, measured) if assignment else []
    # The assignment already says what is wrong. Once is enough.
    said = {kind for spec in specs if spec.outcome is not Outcome.PASS
            for kind in SAME_AS.get(spec.name, ())}
    findings = [f for f in findings if f.kind not in said]
    if info.duration is None:  # or the player would think that it is 0 seconds long
        info = replace(info, duration=measured.length)
    return Report(info, tuple(findings), assignment, tuple(specs), measured)


def scan(
    info: MediaInfo,
    on_progress: Callable[[float], None] = lambda fraction: None,
    should_stop: Callable[[], bool] = lambda: False,
) -> tuple[list[Finding], Measured]:
    """Run every check, the quick one first."""

    def part(start: float, share: float) -> Callable[[float], None]:
        """Turn seconds of video into this check's part of the whole job."""
        def report(seconds: float) -> None:
            if info.duration:
                on_progress(start + share * min(seconds / info.duration, 1.0))
        return report

    sound = scan_for_sound(info, part(0, SOUND_SHARE), should_stop)
    picture = scan_for_black(
        info.path, part(SOUND_SHARE, 1 - SOUND_SHARE), should_stop)
    ending = check_ending(picture, sound, info)
    findings = [
        *check_black(picture), *check_bars(picture.edges, info), *ending,
        *(_on_a_frame(finding, info.frame_rate) for finding in
          (*check_sides(sound), *_not_said(check_silence(sound), ending),
           *check_loudness(sound)))]
    bars = None if picture.edges is None else tuple(bars_on(picture.edges, info))
    return findings, Measured(
        bars, sound.average, sound.highest, max(picture.length, sound.duration),
        next(((f.section.start, f.section.end) for f in ending), None))


def _not_said(silences: list[Finding], ending: list[Finding]) -> list[Finding]:
    """Leave out silence at the end if it only seems long because the picture ended first."""
    return [f for f in silences if not (
        f.kind == "silent_at_end" and ending
        and ending[0].section.start - f.section.start < LONG)]
