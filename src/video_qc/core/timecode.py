"""Turns a frame number into the timecode an editor shows."""

from fractions import Fraction


def timecode(frame: int, rate: Fraction) -> str:
    """Count from 00:00:00:00.

    29.97 and 59.94 use drop-frame timecode, shown with a semicolon, which
    skips some frame numbers so that the timecode keeps up with the clock.
    """
    per_second = max(round(rate), 1)  # a slide show can have less than 1 a second
    drop = rate in (Fraction(30000, 1001), Fraction(60000, 1001))
    if drop:
        skipped = per_second // 15  # 2 numbers a minute at 29.97, 4 at 59.94
        per_minute = per_second * 60 - skipped
        per_ten_minutes = per_minute * 10 + skipped
        tens, rest = divmod(frame, per_ten_minutes)
        # The first minute of every ten skips nothing.
        minutes = max(0, rest - skipped) // per_minute
        frame += skipped * (9 * tens + minutes)
    seconds, frames = divmod(frame, per_second)
    minutes, seconds = divmod(seconds, 60)
    hours, minutes = divmod(minutes, 60)
    mark = ";" if drop else ":"
    return f"{hours:02}:{minutes:02}:{seconds:02}{mark}{frames:02}"
