"""Tests for saying what was fixed. It must never say so when it isn't certain."""

from fractions import Fraction
from pathlib import Path

import pytest

from video_qc.compare import comparable, fixed
from video_qc.core.assignment import Assignment
from video_qc.core.findings import Finding, Outcome
from video_qc.core.specs import ExpectedSpecs, Measured, compare_specs
from video_qc.media.probe import MediaInfo
from video_qc.scan import Report

INFO = MediaInfo(Path("a.mp4"), 1920, 1080, Fraction(30), False, 60.0, "h264", None, ())
RULES = Assignment("Film", ExpectedSpecs(longest=30))


def report(*kinds, rules=None):
    return Report(
        INFO, tuple(Finding("", kind, Outcome.REVIEW, "") for kind in kinds), rules,
        tuple(compare_specs(INFO, rules.expected)) if rules else ())


def fixed_kinds(before, after):
    return [finding.kind for finding in fixed(report(*before), report(*after))]


def test_a_problem_that_is_gone_is_fixed():
    assert fixed_kinds(["gap", "silence"], ["silence"]) == ["gap"]


def test_one_of_two_is_not_called_fixed():
    # We can't tell which of the two black flashes is still there.
    assert fixed_kinds(["gap", "gap"], ["gap"]) == []


@pytest.mark.parametrize("before, after", [
    ("only_left", "all_left"),  # the same problem, but worse
    ("only_left", "only_right"),
    ("only_left", "no_sound"),  # nothing left to hear
    ("too_loud", "distorted"),
    ("too_quiet", "silence"),  # quieter still
    ("silence", "unreadable_sound"),  # couldn't be checked
    ("gap", "covered_gap"),
    ("gap", "all_black"),
    ("long_black", "unreadable_part"),
    ("silent_at_end", "picture_ends_early"),  # left out, because the cause is the same
    ("picture_ends_early", "unreadable_sound"),
])
def test_a_problem_that_may_be_hidden_is_not_fixed(before, after):
    assert fixed_kinds([before], [after]) == []


def test_one_sided_sound_is_not_fixed_by_exporting_in_surround():
    note = Finding("", "surround", Outcome.PASS, "")
    after = Report(INFO, (note,), None, ())
    assert fixed(report("only_left"), after) == []
    assert [f.kind for f in fixed(report("gap"), after)] == ["gap"]


def test_assignment_settings_only_compare_with_the_same_assignment():
    assert len(comparable(report(rules=RULES), report(rules=RULES))) == 1
    assert fixed(report(rules=RULES), report(rules=RULES)) == []  # still too long
    assert comparable(report(rules=RULES), report()) == []


@pytest.mark.parametrize("problem, asked, measured", [
    ("all_quiet", {"loudness": (-16.0, -12.0)}, Measured(loudness=-40.0)),
    ("too_quiet", {"loudness": (-16.0, -12.0)}, Measured(loudness=-25.0)),
    ("border", {"no_bars": True}, Measured(bars=("on all four sides",))),
    ("no_sound", {"needs_sound": True}, Measured()),
])
def test_what_the_assignment_says_instead_is_not_fixed(problem, asked, measured):
    # The check leaves these out when the assignment already says the same.
    rules = ExpectedSpecs(**asked)
    after = Report(INFO, (), Assignment("Film", rules),
                   tuple(compare_specs(INFO, rules, measured)), measured)
    assert after.unmet
    assert fixed(report(problem), after) == []


@pytest.mark.parametrize("before", ["too_loud", "distorted", "too_quiet", "only_left"])
def test_a_very_quiet_video_hides_other_sound_problems(before):
    assert fixed_kinds([before], ["all_quiet"]) == []


def test_missing_the_loudness_does_not_hide_other_sound_problems():
    rules, measured = ExpectedSpecs(loudness=(-16.0, -12.0)), Measured(loudness=-20.0)
    after = Report(INFO, (), Assignment("Film", rules),
                   tuple(compare_specs(INFO, rules, measured)), measured)
    assert [f.kind for f in fixed(report("only_left"), after)] == ["only_left"]
