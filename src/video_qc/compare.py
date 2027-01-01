"""Compares a new version of a video with the one that was checked before it.

Editing moves everything along the timeline, so problems can't be matched by time.
One only counts as fixed when nothing of its kind is left. That can say too little,
but it never tells a student that something is fixed when it may not be.
"""

from video_qc.checks.loudness import QUIET_VIDEO
from video_qc.core.findings import Finding
from video_qc.core.specs import SpecResult
from video_qc.scan import SAME_AS, Report

# Kinds that are really the same problem.
_ALIKE = [
    {"gap", "covered_gap"},
    {"long_black", "all_black"},
    {"only_left", "all_left", "only_right", "all_right", "louder_left", "louder_right",
     "surround"},
    {"silence", "all_silent", "no_sound", "silent_at_start", "silent_at_end",
     "too_quiet", "all_quiet"},
    {"too_loud", "distorted"},
    {"border", "uneven_bars"},
]

# These hide other problems. With no sound at all, for example, nothing can be on
# only one side.
_HIDES_PICTURE = {"all_black", "unreadable_part"}
_HIDES_SOUND = {"all_silent", "no_sound", "unreadable_sound", "all_quiet"}
_PICTURE = _ALIKE[0] | _ALIKE[1] | _ALIKE[-1] | {"unreadable_part"}

Problem = SpecResult | Finding


def comparable(before: Report, after: Report) -> list[Problem]:
    """The earlier problems that the new check also looked for."""
    same_rules = before.assignment == after.assignment
    return [*(before.unmet if same_rules else []), *before.to_review]


def fixed(before: Report, after: Report) -> list[Problem]:
    """The earlier problems that are gone."""
    unmet = {result.name for result in after.unmet}
    # Dismissing a problem isn't the same as fixing it.
    left = {finding.kind for finding in (*after.to_review, *after.dismissed)}
    # The check leaves these out when the assignment already says the same.
    said = {kind for name in unmet for kind in SAME_AS.get(name, ())}
    if "picture_ends_early" in left:
        left.add("silent_at_end")  # the check leaves this out, as it has the same cause
    # This is only a note, but it means that the two sides weren't compared.
    left |= {"surround"} & {finding.kind for finding in after.findings}
    return [
        problem for problem in comparable(before, after)
        if (problem.name not in unmet if isinstance(problem, SpecResult)
            else _is_gone(problem.kind, left | said, left | said - _not_that_quiet(after)))
    ]


def _not_that_quiet(after: Report) -> set[str]:
    """Missing the loudness only hides other problems if the video is very quiet."""
    level = after.measured.loudness
    return {"all_quiet"} if level is None or level >= QUIET_VIDEO else set()


def _is_gone(kind: str, left: set[str], in_the_way: set[str]) -> bool:
    alike = next((group for group in _ALIKE if kind in group), {kind})
    hides = _HIDES_PICTURE if kind in _PICTURE else _HIDES_SOUND
    return not (left & alike or in_the_way & hides)
