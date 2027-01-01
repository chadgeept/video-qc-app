"""Compares a video's actual specs with the ones you expect."""

from dataclasses import dataclass
from fractions import Fraction

from video_qc.core.findings import Outcome
from video_qc.core.units import (
    clock, format_channels, format_loudness, format_peak, format_rate, format_resolution,
    format_sample_rate, format_shape, shapes_match,
)
from video_qc.media.probe import MediaInfo, rates_match


@dataclass(frozen=True)
class ExpectedSpecs:
    """What you asked for. Anything left as None is not judged."""

    resolution: tuple[int, int] | None = None
    frame_rate: Fraction | None = None
    sample_rate: int | None = None
    shortest: int | None = None  # seconds
    longest: int | None = None
    needs_sound: bool = False
    shape: Fraction | None = None  # width compared with height, at any size
    no_bars: bool = False
    loudness: tuple[float, float] | None = None  # lowest and highest average, in LUFS
    highest_peak: float | None = None  # dB, counting what happens between samples
    channels: int | None = None  # 1 is mono and 2 is stereo


@dataclass(frozen=True)
class Measured:
    """What only a full scan can tell. None means that it couldn't be measured."""

    bars: tuple[str, ...] | None = None  # where they are. Empty means there are none
    loudness: float | None = None
    peak: float | None = None
    length: float | None = None  # seconds, for a file that doesn't say
    # Where the picture and the sound end, but only if the picture ends too soon.
    uneven_end: tuple[float, float] | None = None


@dataclass(frozen=True)
class SpecResult:
    name: str
    outcome: Outcome
    expected: str
    actual: str


def compare_specs(info: MediaInfo, expected: ExpectedSpecs,
                  measured: Measured = Measured()) -> list[SpecResult]:
    """Return one result for each spec that was set."""
    results = []
    if expected.resolution is not None:
        results.append(_resolution(info, expected.resolution))
    if expected.shape is not None:
        results.append(SpecResult(
            "Shape", _met(shapes_match(info.shape, expected.shape)),
            format_shape(expected.shape), format_shape(info.shape)))
    if expected.no_bars:
        results.append(_bars(measured.bars))
    if expected.frame_rate is not None:
        results.append(_frame_rate(info, expected.frame_rate))
    if expected.sample_rate is not None:
        results.append(_sample_rate(info, expected.sample_rate))
    if expected.shortest is not None or expected.longest is not None:
        results.append(_length(
            info, expected.shortest, expected.longest, measured.uneven_end))
    if expected.needs_sound:
        results.append(_sound(info))
    if info.audio or not expected.needs_sound:  # no sound only needs saying once
        results += _levels(info, expected, measured)
    return results


def _levels(info: MediaInfo, expected: ExpectedSpecs,
            measured: Measured) -> list[SpecResult]:
    """Only the first sound track, which is the one that players use."""
    results = []
    unknown = "unknown" if info.audio else "no sound"
    if expected.channels is not None:
        actual = info.audio[0].channels if info.audio else None
        results.append(SpecResult(
            "Channels", _met(actual == expected.channels),
            format_channels(expected.channels),
            format_channels(actual) if actual else unknown))
    if expected.loudness is not None:
        low, high = expected.loudness
        results.append(_level(
            "Loudness", measured.loudness, low, high, format_loudness, unknown,
            format_loudness_range(low, high)))
    if expected.highest_peak is not None:
        results.append(_level(
            "Highest peak", measured.peak, None, expected.highest_peak, format_peak,
            unknown, f"{format_peak(expected.highest_peak)} or lower"))
    return results


def _level(name, actual, low, high, words, unknown, expected) -> SpecResult:
    if actual is None:
        return SpecResult(name, Outcome.REVIEW, expected, unknown)
    actual = round(actual, 1)  # judge the number that people see
    return SpecResult(name, _met((low is None or actual >= low) and actual <= high),
                      expected, words(actual))


def _met(matches: bool) -> Outcome:
    return Outcome.PASS if matches else Outcome.FAIL


def _resolution(info: MediaInfo, expected: tuple[int, int]) -> SpecResult:
    actual = (info.width, info.height)
    return SpecResult(
        "Resolution",
        _met(actual == expected),
        format_resolution(*expected),
        format_resolution(*actual),
    )


def _bars(bars: tuple[str, ...] | None) -> SpecResult:
    if bars is None:
        return SpecResult("Black bars", Outcome.REVIEW, "no black bars", "too dark to tell")
    return SpecResult("Black bars", _met(not bars), "no black bars",
                      f"black bars {' and '.join(bars)}" if bars else "none")


def _frame_rate(info: MediaInfo, expected: Fraction) -> SpecResult:
    if info.frame_rate is None:
        outcome, actual = Outcome.REVIEW, "unknown"
    elif info.may_be_variable:
        # An average can't prove the rate is right or wrong all the way through.
        outcome = Outcome.REVIEW
        actual = f"{format_rate(info.frame_rate)} on average, may be variable"
    else:
        outcome = _met(rates_match(info.frame_rate, expected))
        actual = format_rate(info.frame_rate)
    return SpecResult("Frame rate", outcome, format_rate(expected), actual)


def _sample_rate(info: MediaInfo, expected: int) -> SpecResult:
    """Every audio track has to match. A video with no audio does not."""
    rates = [track.sample_rate for track in info.audio]
    matches = bool(rates) and all(rate == expected for rate in rates)
    actual = ", ".join(format_sample_rate(r) for r in dict.fromkeys(rates))
    return SpecResult(
        "Sample rate", _met(matches), format_sample_rate(expected), actual or "no audio"
    )


def _length(info: MediaInfo, shortest: int | None, longest: int | None,
            uneven_end: tuple[float, float] | None) -> SpecResult:
    """Less than a second over or under is fine.

    Exports often run a few frames past the length an editor shows, and nobody
    should be told that 1:00 is longer than 1:00.

    If the picture ends before the sound, the video has two lengths. Neither one can show
    that it matches, but it doesn't match if both are wrong.
    """
    def fits(length: float) -> bool:
        return ((shortest is None or length > shortest - 1)
                and (longest is None or length < longest + 1))

    expected = format_length_range(shortest, longest)
    if uneven_end:
        return SpecResult(
            "Length", Outcome.REVIEW if any(map(fits, uneven_end)) else Outcome.FAIL,
            expected, format_uneven_end(*uneven_end))
    if info.duration is None:
        return SpecResult("Length", Outcome.REVIEW, expected, "unknown")
    return SpecResult(
        "Length", _met(fits(info.duration)), expected, clock(info.duration))


def _sound(info: MediaInfo) -> SpecResult:
    """Only looks for a sound track. It can't tell whether the track is silent."""
    found = "sound track" if info.audio else "no sound track"
    return SpecResult("Sound", _met(bool(info.audio)), "sound track", found)


def format_loudness_range(low: float, high: float) -> str:
    return f"{low:g} to {format_loudness(high)}"


def format_uneven_end(picture: float, sound: float) -> str:
    return f"{clock(picture)} of picture and {clock(sound)} of sound"


def format_length_range(shortest: int | None, longest: int | None) -> str:
    if longest is None:
        return f"at least {clock(shortest)}"
    if shortest is None:
        return f"up to {clock(longest)}"
    return f"{clock(shortest)} to {clock(longest)}"
