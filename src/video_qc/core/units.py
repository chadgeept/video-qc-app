"""Turns what a person types into exact values, and back into text."""

import re
from fractions import Fraction

# These have a slightly slower version: 24 has 23.976, 30 has 29.97, and so on.
RATES_WITH_SLOWER_VERSION = (24, 30, 48, 60, 120)

KNOWN_SHAPES = tuple(Fraction(*sides) for sides in (
    (16, 9), (9, 16), (1, 1), (4, 3), (3, 4), (4, 5)))


def parse_resolution(text: str) -> tuple[int, int]:
    """"3840x2160" becomes (3840, 2160)."""
    match = re.fullmatch(r"\s*(\d+)\s*[xX×]\s*(\d+)\s*", text)
    if not match or 0 in (int(match[1]), int(match[2])):
        raise ValueError(f'"{text}" is not a resolution. Use a form like 1920x1080.')
    return int(match[1]), int(match[2])


def parse_frame_rate(text: str) -> Fraction:
    """"23.976" and "23.98" both become the exact rate, 24000/1001."""
    try:
        # "1e999999999" would take forever to work out, so refuse that form.
        rate = Fraction(0 if "e" in text.lower() else text.strip())
    except (ValueError, ZeroDivisionError):
        rate = Fraction(0)
    if not 0 < rate <= 1000:
        raise ValueError(f'"{text}" is not a frame rate. Use a number like 23.976.')
    for whole in RATES_WITH_SLOWER_VERSION:
        exact = Fraction(whole * 1000, 1001)
        if abs(rate - exact) < Fraction(6, 1000):
            return exact
    return rate


def parse_sample_rate(text: str) -> int:
    """"48", "48kHz" and "48000" all become 48000."""
    match = re.fullmatch(r"\s*(\d+(?:\.\d+)?)\s*(?:k?hz)?\s*", text, re.IGNORECASE)
    number = Fraction(match[1]) if match else Fraction(0)
    if number <= 0:
        raise ValueError(f'"{text}" is not a sample rate. Use a number like 48.')
    return round(number * 1000 if number < 1000 else number)


def parse_length(text: str) -> int:
    """"1:30" becomes 90 seconds, and "1:00:00" becomes 3600."""
    match = re.fullmatch(r"\s*(?:(\d{1,2}):)?(\d{1,3}):([0-5]\d)\s*", text)
    if not match:
        # A plain "5" is refused because it could mean minutes or seconds.
        raise ValueError(
            f'"{text}" is not a length. Use minutes and seconds, like 1:30.'
        )
    hours, minutes, seconds = (int(part or 0) for part in match.groups())
    return hours * 3600 + minutes * 60 + seconds


def parse_shape(text: str) -> Fraction:
    """"16:9" becomes 16/9."""
    match = re.fullmatch(r"\s*(\d{1,4})\s*:\s*(\d{1,4})\s*", text)
    if not match or 0 in (int(match[1]), int(match[2])):
        raise ValueError(f'"{text}" is not a picture shape. Use a form like 16:9.')
    return Fraction(int(match[1]), int(match[2]))


def shapes_match(a: float, b: float) -> bool:
    """Allow for sizes that are rounded to whole pixels, such as 1366 x 768."""
    return abs(a / b - 1) < 0.01


def format_shape(shape: float) -> str:
    """1.78 becomes "16:9". One without a well-known name becomes "2.40:1"."""
    for known in KNOWN_SHAPES:
        if shapes_match(shape, known):
            return f"{known.numerator}:{known.denominator}"
    return f"{float(shape):.2f}:1"


def format_resolution(width: int, height: int) -> str:
    return f"{width} x {height}"


def format_rate(rate: Fraction) -> str:
    """24000/1001 becomes "23.976 fps", and 25 becomes "25 fps"."""
    return f"{float(rate):.3f}".rstrip("0").rstrip(".") + " fps"


def format_channels(count: int) -> str:
    return {1: "mono", 2: "stereo"}.get(count, f"{count} channels")


def format_loudness(level: float) -> str:
    return f"{level:.1f}".removesuffix(".0") + " LUFS"


def format_peak(level: float) -> str:
    return f"{level:.1f}".removesuffix(".0") + " dB"


def format_sample_rate(rate: int) -> str:
    return f"{rate / 1000:g} kHz"


def clock(seconds: float) -> str:
    """75.4 seconds becomes "1:15"."""
    minutes, seconds = divmod(int(seconds), 60)
    hours, minutes = divmod(minutes, 60)
    if hours:
        return f"{hours}:{minutes:02}:{seconds:02}"
    return f"{minutes}:{seconds:02}"
