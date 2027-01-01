"""The words students and teachers read.

Every problem says what happened, where, why it matters and what to do about it.
Keep video jargon out of this file.
"""

from dataclasses import dataclass

from video_qc.checks import loudness, sides, silence
from video_qc.core.assignment import Assignment
from video_qc.core.findings import Finding, Outcome, Section
from video_qc.core.specs import (
    Measured, SpecResult, format_length_range, format_loudness_range, format_uneven_end,
)
from video_qc.core.timecode import timecode
from video_qc.core.units import (
    clock, format_channels, format_loudness, format_peak, format_rate, format_resolution,
    format_sample_rate, format_shape,
)
from video_qc.display import CODEC_NAMES
from video_qc.media.probe import MediaInfo
from video_qc.scan import SOUND_SHARE, Report

# How serious something is. This only changes how a finding is shown. What gets
# found is decided in checks/.
LEVELS = {
    "fix": "Fix this",
    "check": "Check this",  # it could be on purpose
    "note": "Good to know",
    "ok": "Fixed",
}

# These are hardly ever on purpose.
MISTAKES = {
    "gap", "covered_gap", "all_black", "all_silent",
    "only_left", "only_right", "all_left", "all_right", "picture_ends_early",
}

# A film can be loud or quiet in dozens of places. From this many, they share one card,
# so that one habit doesn't bury everything else.
REPEATS = {"too_loud", "too_quiet", "distorted"}
SHARE_FROM = 3

PICTURE, SOUND, ASSIGNMENT = "Picture", "Sound", "Assignment"

# Assignments can only ask for these.
SPEC_NAMES = {
    "Length": "Length",
    "Resolution": "Picture size",
    "Shape": "Picture shape",
    "Black bars": "Black bars",
    "Frame rate": "Frame rate",
    "Sound": "Sound",
    "Channels": "Mono or stereo",
    "Loudness": "Loudness",
    "Highest peak": "Highest peak",
}

WHAT_IT_DOES = (
    "Finds black flashes, black bars, and sound that is missing, on one side, or too loud "
    "or quiet. Then it tells you how to fix them.")
WATCH_IT = (
    "Watch it once all the way through before you turn it in. This can't catch "
    "everything.")


@dataclass(frozen=True)
class Card:
    level: str  # one of LEVELS
    group: str  # PICTURE, SOUND or ASSIGNMENT
    title: str
    why: str
    how: str
    places: tuple[float, ...] = ()  # where to look, in seconds
    timecode: str = ""
    caption: str = ""  # shown over the picture
    findings: tuple[Finding, ...] = ()  # empty when it is about the assignment

    @property
    def seconds(self) -> float | None:
        return self.places[0] if self.places else None

    @property
    def at(self) -> str:
        if len(self.places) > 1:
            return _count(len(self.places), "place")
        return clock(self.places[0]) if self.places else ""


# Above each part of the list of results.
HEADINGS = {"fix": "To fix", "check": "To check", "note": "Good to know"}
DISMISSED = "Dismissed"


def headline(fix: int, check: int, has_assignment: bool = False,
             before: int = 0, before_name: str = "",
             dismissed: int = 0) -> tuple[str, str]:
    """The main result, and the line under it.

    before is how many problems the last version had, if there was one.
    """
    count = fix + check
    if count:
        words = f"{_to_do(fix, check)}."
        words += f" There were {before} last time." if before > 1 else (
            " There was 1 last time." if before else " Pick one to see it.")
        return ("1 thing to look at" if count == 1 else f"{count} things to look at",
                words)
    if dismissed:
        return "Nothing left to look at", f"You dismissed {dismissed}. {WATCH_IT}"
    if before:
        return ("The problem is fixed" if before == 1
                else f"All {before} problems are fixed",
                f"Compared with {before_name}. {WATCH_IT}")
    if has_assignment:
        return ("Matches the assignment settings",
                f"No black gaps or sound problems either. {WATCH_IT}")
    return "No black gaps or sound problems found", WATCH_IT


def stage(fraction: float) -> tuple[str, str]:
    """What is happening now, and what is already done."""
    if fraction < SOUND_SHARE:
        return "Listening to the sound", ""
    return "Looking at every frame", "Sound is done. "


def running_for(seconds: int) -> str:
    return f"Running for {_count(seconds, 'second')}."


def level(finding: Finding) -> str:
    if finding.outcome is Outcome.PASS:
        return "note"
    return "fix" if finding.kind in MISTAKES else "check"


def group(findings: list[Finding]) -> list[tuple[Finding, ...]]:
    """Put a sound problem that keeps coming back together, where it first happens."""
    kinds = [finding.kind for finding in findings]
    groups: dict[object, list[Finding]] = {}
    for number, finding in enumerate(findings):
        shared = finding.kind in REPEATS and kinds.count(finding.kind) >= SHARE_FROM
        groups.setdefault(finding.kind if shared else number, []).append(finding)
    return [tuple(found) for found in groups.values()]


def describe_all(findings: list[Finding], info: MediaInfo) -> list[Card]:
    return [describe(found[0], info, found[1:]) for found in group(findings)]


def describe(finding: Finding, info: MediaInfo,
             others: tuple[Finding, ...] = ()) -> Card:
    """One card. others are more of the same kind, to share it."""
    findings = (finding, *others)
    section = finding.section
    group = SOUND if finding.check in (loudness.NAME, sides.NAME, silence.NAME) else PICTURE
    length = _length(section) if section else ""
    when = f"for {length}" if len(findings) == 1 else f"in {len(findings)} places"
    title, why, how = _words(
        finding.kind, length, when, *map(clock, (section.start, section.end) if section else ()))
    black = "black" in finding.kind or finding.kind == "gap"
    caption = "The picture is black here" if black else ""
    if finding.kind == "picture_ends_early":
        caption = "The picture has ended here"
    return Card(
        level(finding), group, title, why, how,
        places=tuple(found.section.start for found in findings if found.section),
        timecode=_timecode(section, info) if section and len(findings) == 1 else "",
        caption=caption,
        findings=findings,
    )


def problems(report: Report) -> list[Card]:
    """Everything that someone should fix or check."""
    return [*map(describe_unmet, report.unmet),
            *describe_all(report.to_review, report.info)]


def count(problems: list[SpecResult | Finding]) -> int:
    """How many cards these would be."""
    findings = [problem for problem in problems if isinstance(problem, Finding)]
    return len(problems) - len(findings) + len(group(findings))


def batch_result(result: Report | str) -> tuple[str, str]:
    """One video in a list of many: what to say, and how serious it is."""
    if isinstance(result, str):
        return f"Couldn't be checked. {result}", "fix"
    levels = [card.level for card in problems(result)]
    parts = _to_do(levels.count("fix"), levels.count("check"))
    dismissed = count(result.set_aside)
    aside = f". {dismissed} dismissed" if dismissed else ""
    if not parts:
        return ("Nothing left to look at" if aside else "No problems found") + aside, "ok"
    return parts + aside, "fix" if "fix" in levels else "check"


def batch_headline(total: int, checked: int, fix: int, check: int,
                   failed: int) -> tuple[str, str]:
    """The result for many videos. fix, check and failed count videos."""
    needed = fix + check + failed
    if checked < total:
        title = f"Stopped after {checked} of {_count(total, 'video')}"
    elif needed:
        title = (f"{needed} of {_count(total, 'video')} "
                 f"{'needs' if needed == 1 else 'need'} a look")
    else:
        title = f"No problems found in {_count(total, 'video')}"
    parts = [f"{number} {words}" for number, words in (
        (fix, "with something to fix"), (check, "with something to check"),
        (failed, "that couldn't be checked")) if number]
    if not parts:
        return title, "This can't catch everything, so still watch each one."
    listed = " and ".join(filter(None, (", ".join(parts[:-1]), parts[-1])))
    return title, f"{listed}. Pick a video to see more."


def skipped_files(number: int, in_app: bool = True) -> str:
    """Files in a folder that could be videos, but have an unknown ending or none."""
    it, them = ("it", "it") if number == 1 else ("one", "them")
    words = f"{_count(number, 'other file')} {'was' if number == 1 else 'were'} not checked"
    if in_app:  # a file that is chosen by hand is always tried
        return f"{words}. If {it} is a video, drop it on the window by itself."
    return f"{words}, because Video QC didn't recognize {them}."


def _to_do(fix: int, check: int) -> str:
    return " and ".join(f"{number} to {word}" for number, word in
                        ((fix, "fix"), (check, "check")) if number)


def _words(kind: str, length: str, when: str,
           start: str = "", end: str = "") -> tuple[str, str, str]:
    """The title, why it matters and what to do.

    when is "for 2 seconds", or "in 5 places" when several share a card. start and end are
    times, like "0:08".
    """
    if kind.startswith(("only_", "all_")) and kind.endswith(("left", "right")):
        side = kind.partition("_")[2]
        other = "right" if side == "left" else "left"
        why = (f"People on the {other} side of the room may not hear it. This often "
               "happens when one microphone is recorded to one side.")
        if kind.startswith("only_"):
            return (f"Sound only on the {side}", f"It lasts {length}. {why}",
                    "In your editor, set this clip's audio to play on both sides.")
        return (f"All the sound is on the {side}", why,
                "In your editor, set the audio to play on both sides, then export "
                "again.")
    if kind.startswith("louder_"):
        side = kind.partition("_")[2]
        return (f"Much louder on the {side}",
                f"The {side} side is much louder {when}, so the sound seems to come from "
                "one place. If you planned that, leave it.",
                "If not, look at the pan or balance setting for this clip in your "
                "editor, and set it to the center.")
    return {
        "gap": (
            "Black flash",
            f"The screen goes black for {length}, which looks like a blink on a big "
            "screen. There is probably a tiny gap between two clips.",
            "Zoom in on your timeline here and close the gap.",
        ),
        "covered_gap": (
            "Black flash behind text",
            f"The video goes black for {length} while text or a logo on top stays "
            "visible.",
            "Look for a tiny gap between the clips underneath.",
        ),
        "long_black": (
            "Black screen",
            f"The screen is black for {length}. If you planned a fade or a pause, "
            "leave it.",
            "If not, look for a missing clip here.",
        ),
        "border": (
            "Black on all four sides",
            "The picture is smaller than the screen, with black all the way around it. "
            "This often happens when a video is put in a project of a different shape.",
            "In your editor, scale the video up until it fills the frame, then export "
            "again.",
        ),
        "uneven_bars": (
            "Black bars that don't match",
            "There is more black on one side of the picture than on the other, so it "
            "looks off-center.",
            "In your editor, center the video or scale it up to fill the frame, then "
            "export again.",
        ),
        "bars_top": (
            "Black bars at the top and bottom",
            "The picture is wider than the screen. Many films look like this on purpose, "
            "so it is only here to let you know.",
            "If you didn't plan it, scale the video up in your editor to fill the frame.",
        ),
        "bars_sides": (
            "Black bars at the left and right",
            "The picture is narrower than the screen. That is normal for a video from a "
            "phone held upright, so it is only here to let you know.",
            "If you didn't plan it, scale the video up in your editor to fill the frame.",
        ),
        "all_black": (
            "The whole video is black",
            "There is nothing to see from start to end.",
            "Make sure your video track is turned on in your editor, then export "
            "again.",
        ),
        "black_at_start": (
            "Black at the start",
            f"It lasts {length}. This is often on purpose, so it is only here to let "
            "you know.",
            "If it is longer than you meant, trim the start before you export.",
        ),
        "black_at_end": (
            "Black at the end",
            f"It lasts {length}. This is often on purpose, so it is only here to let "
            "you know.",
            "If it is longer than you meant, trim the end before you export.",
        ),
        "black_fade": (
            "Fade through black",
            f"The picture fades to black for {length}, then fades back in. This is "
            "usually on purpose, so it is only here to let you know.",
            "If you didn't add a fade, take it off in your editor.",
        ),
        "picture_ends_early": (
            "The picture ends before the sound",
            f"The picture ends at {start}, but the sound track goes on until {end}. After "
            "the picture ends, people may see a black screen or a picture that is stuck.",
            "In your editor, go to the end of your timeline. Cut off any sound that is left "
            "over, or add the clip that is missing. Then export again.",
        ),
        "unreadable_part": (
            "Part of the picture can't be read",
            "The file may be damaged, so this check could have missed something.",
            "Export it from your editor again, then check the new file.",
        ),
        "silence": (
            "No sound",
            f"The sound drops out completely for {length}. If you planned that, "
            "leave it.",
            "If not, look for a gap or a muted clip in your audio here.",
        ),
        "too_loud": (
            "Much louder than the rest",
            f"The sound jumps up {when}. In a room with big speakers, that can "
            "make people cover their ears. If you planned it, leave it.",
            "If not, turn this part down in your editor.",
        ),
        "too_quiet": (
            "Much quieter than the rest",
            f"The sound drops a lot {when}, so people may not hear it. If you "
            "planned that, leave it.",
            "If not, turn this part up in your editor until it matches the rest. "
            "Background noise gets louder too, so listen to it again afterward.",
        ),
        "distorted": (
            "As loud as it can go",
            f"The sound stays at the very top of what a video file can hold {when}. "
            "Loud music can do that and be fine, but voices may crackle or buzz.",
            "Listen to it. If it crackles, turn it down in your editor. If it still "
            "does, it was recorded too loud and may need another take.",
        ),
        "all_quiet": (
            "The whole video is very quiet",
            "People may not hear it, even with the volume turned up.",
            "Raise the volume of the whole video in your editor, then export again.",
        ),
        "all_silent": (
            "The whole video is silent",
            "It has a sound track, but nothing can be heard.",
            "Make sure your audio isn't muted in your editor, then export again.",
        ),
        "silent_at_start": (
            "Silence at the start",
            f"It lasts {length}. This is often on purpose.",
            "If you should hear something sooner, check the start of your audio.",
        ),
        "silent_at_end": (
            "Silence at the end",
            f"It lasts {length}. This is often on purpose.",
            "If your music or voices should last longer, check the end of your audio.",
        ),
        "no_sound": (
            "This video has no sound",
            "The file has no sound track. If you meant it to be silent, leave it.",
            "If not, make sure audio is turned on in your export settings.",
        ),
        "surround": (
            "Surround sound",
            "This video's sound is made for more than two speakers, so the app can't "
            "check if it is stronger on one side.",
            "Listen with headphones, or export it in stereo and check it again.",
        ),
        "unreadable_sound": (
            "Some of the sound can't be read",
            "The file may be damaged, so this check could have missed something.",
            "Listen all the way through. If something is wrong, export it from your "
            "editor again.",
        ),
    }[kind]


def summary(assignment: Assignment) -> str:
    """Everything an assignment asks for, on one line."""
    expected = assignment.expected
    parts = []
    if expected.shortest is not None or expected.longest is not None:
        parts.append(format_length_range(expected.shortest, expected.longest))
    if expected.resolution is not None:
        parts.append(format_resolution(*expected.resolution))
    if expected.shape is not None:
        parts.append(format_shape(expected.shape))
    if expected.no_bars:
        parts.append("no black bars")
    if expected.frame_rate is not None:
        parts.append(format_rate(expected.frame_rate))
    if expected.needs_sound:
        parts.append("with sound")
    if expected.channels is not None:
        parts.append(format_channels(expected.channels))
    if expected.loudness is not None:
        parts.append(format_loudness_range(*expected.loudness))
    if expected.highest_peak is not None:
        parts.append(f"peaks up to {format_peak(expected.highest_peak)}")
    return ", ".join(parts)


def describe_unmet(result: SpecResult) -> Card:
    """What to do when a video doesn't match the assignment."""
    asked = f"The assignment asks for {result.expected}. Yours is {result.actual}."
    if result.outcome is Outcome.REVIEW:
        return Card(
            "check", ASSIGNMENT, f"{SPEC_NAMES[result.name]} could not be confirmed",
            asked, "Check your export settings, or ask your teacher.",
        )
    title, why, how = {
        "Length": (
            "The length doesn't match", asked, "Change your edit, then export again.",
        ),
        "Resolution": (
            "The picture size doesn't match", asked,
            "Change the size in your project and export settings, then export again.",
        ),
        "Shape": (
            "The picture shape doesn't match", asked,
            "Change the shape of your project in your editor, make sure your video "
            "fills the frame, then export again.",
        ),
        "Black bars": (
            "There are black bars",
            f"The assignment asks for no black bars. Yours has {result.actual}.",
            "In your editor, scale the video up to fill the frame, then export again.",
        ),
        "Frame rate": (
            "The frame rate doesn't match", asked,
            "Change the frame rate in your export settings, then export again.",
        ),
        "Channels": (
            "The sound is not " + result.expected, asked,
            "Change the audio channels in your export settings, then export again.",
        ),
        "Loudness": (
            "The loudness doesn't match", f"{asked} Numbers closer to 0 are louder.",
            "Turn the whole video up or down in your editor, then export again. Many "
            "editors can do this for you, and call it \"normalize\".",
        ),
        "Highest peak": (
            "The loudest moment is too loud", f"{asked} Numbers closer to 0 are louder.",
            "Turn down the loudest parts in your editor, or add a limiter, then export "
            "again.",
        ),
        "Sound": (
            "There is no sound", "The assignment asks for sound.",
            "Make sure your audio tracks are turned on, and that audio is turned on in "
            "your export settings.",
        ),
    }[result.name]
    return Card("fix", ASSIGNMENT, title, why, how)


def describe_met(result: SpecResult) -> tuple[str, str]:
    if result.name == "Sound":
        return "Sound", "Has a sound track"
    if result.name == "Channels":
        return "Sound", result.actual.capitalize()
    return SPEC_NAMES[result.name], result.actual


def details_row(result: SpecResult) -> str:
    """The row of the video details that shows what this rule is about."""
    return "Sound" if result.name == "Channels" else SPEC_NAMES.get(result.name, "")


def details(info: MediaInfo, measured: Measured = Measured()) -> list[tuple[str, str]]:
    if info.width == info.height:
        shape = "square"
    else:
        shape = "wide" if info.width > info.height else "tall"
    rate = "Unknown" if info.frame_rate is None else format_rate(info.frame_rate)
    if info.may_be_variable:
        rate = f"About {rate}, and it may change"
    bars = [] if measured.bars is None else [
        ("Black bars", " and ".join(measured.bars).removeprefix("at the ").capitalize()
         or "None")]
    return [
        ("Picture size", f"{format_resolution(info.width, info.height)} ({shape})"),
        ("Picture shape", format_shape(info.shape)),
        *bars,
        ("Frame rate", rate),
        ("Length", format_uneven_end(*measured.uneven_end) if measured.uneven_end
         else "Unknown" if info.duration is None else clock(info.duration)),
        ("Sound", _sound(info)),
        *(() if measured.loudness is None else (
            ("Loudness", format_loudness(measured.loudness)),)),
        *(() if measured.peak is None else (
            ("Highest peak", format_peak(measured.peak)),)),
        ("Format", " and ".join(_codec(name) for name in
                                (info.video_codec, *(a.codec for a in info.audio[:1])))),
    ]


def _sound(info: MediaInfo) -> str:
    if not info.audio:
        return "No sound in this file"
    first = info.audio[0]
    sides = {1: "Mono", 2: "Stereo"}.get(first.channels, f"{first.channels} channels")
    return f"{sides}, {format_sample_rate(first.sample_rate)}"


def _codec(name: str) -> str:
    return CODEC_NAMES.get(name, name.upper())


def _length(section: Section) -> str:
    seconds = section.end - section.start
    if seconds >= 1:
        text = f"{seconds:.1f}".removesuffix(".0")
        return "1 second" if text == "1" else f"{text} seconds"
    return _count(section.frames, "frame")


def _count(number: int, thing: str) -> str:
    return f"{number} {thing}" if number == 1 else f"{number} {thing}s"


def _timecode(section: Section, info: MediaInfo) -> str:
    # Timecode needs a steady frame rate, and counts the frames within each second.
    if info.frame_rate is None or info.may_be_variable or info.frame_rate < 1:
        return ""
    return timecode(section.start_frame, info.frame_rate)
