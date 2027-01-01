"""Asks FFmpeg how loud a video is, and where it or one of its sides has no sound."""

from collections.abc import Callable
from dataclasses import dataclass
from fractions import Fraction
from math import log10

from video_qc.core.findings import Section
from video_qc.media.ffmpeg import MediaError, analyse
from video_qc.media.probe import MediaInfo

# Sound quieter than this counts as silence. It is far below a quiet room, so it
# finds places with no sound at all and not places where nobody is talking.
SILENT = -60  # dB

# To tell the two sides apart, one must be quieter than QUIET while the other is
# louder than LOUD. The quiet one gets more room than SILENT, because a microphone
# input with nothing plugged in still hisses, and exporting to AAC makes that about
# 5 dB louder. The space between them means that two sides that are nearly the same
# are never reported.
QUIET = -45  # dB
LOUD = -35  # dB

# Shorter silence is common between lines of speech that were cut apart.
SHORTEST = 1.0  # seconds

# Loudness is read this often, using the broadcast standard (LUFS). It counts sounds
# the way our ears do, so deep rumbles matter less than voices.
STEP = 0.1  # seconds
RATE = 48_000  # samples a second
NOTHING = -70.0  # the standard ignores anything quieter


@dataclass(frozen=True)
class SoundScan:
    duration: float  # seconds
    frame_rate: Fraction | None = None
    silent: tuple[Section, ...] = ()  # nothing on any side
    # These stay empty unless the sound is stereo.
    left_quiet: tuple[Section, ...] = ()
    right_quiet: tuple[Section, ...] = ()
    left_not_loud: tuple[Section, ...] = ()
    right_not_loud: tuple[Section, ...] = ()
    sides: tuple[tuple[float, float], ...] = ()  # left and right each second, in dB
    average: float | None = None  # loudness of the whole video, leaving out pauses
    highest: float | None = None  # the true peak, in dB. It can be a little above 0
    loudness: tuple[float, ...] = ()  # one for each STEP
    peaks: tuple[float, ...] = ()  # the highest point in each STEP
    has_track: bool = True
    surround: bool = False  # more than left and right, so the sides are not compared
    had_errors: bool = False  # FFmpeg had trouble reading the sound
    ends: float | None = None  # seconds, where the track itself stops

    def section(self, start: float, end: float) -> Section:
        rate = self.frame_rate or 0
        return Section(round(start * rate), round(end * rate), start, end)


def scan_for_sound(
    info: MediaInfo,
    on_progress: Callable[[float], None] = lambda seconds: None,
    should_stop: Callable[[], bool] = lambda: False,
) -> SoundScan:
    """Listen once to the first sound track, which is the one that players use."""
    if not info.audio:
        return SoundScan(info.duration or 0.0, info.frame_rate, has_track=False)

    # One rate for every video, or the readings below would drift out of time. The rest
    # is for sound that starts late.
    filters = [
        f"aresample={RATE}:async=1:first_pts=0",
        # Label every block, so that the last one shows where the sound ends.
        "ametadata=mode=add:key=video_qc:value=1",
        "ametadata=mode=print:file=blocks.txt",
        "ametadata=mode=delete",
    ]
    if info.duration:
        filters.append(f"apad=whole_dur={info.duration}")  # or stop early
    filters += _listen(SILENT, "silent.txt")
    if info.audio[0].channels == 2:
        filters += _listen(QUIET, "quiet.txt", each_side=True)
        filters += _listen(LOUD, "not_loud.txt", each_side=True)
    # Mono plays from both speakers, which makes it louder. The standard only counts that
    # when it is told to.
    mono = ":dualmono=true" if info.audio[0].channels == 1 else ""
    filters += [
        f"ebur128=metadata=1:framelog=quiet:peak=true{mono}",
        "ametadata=mode=print:key=lavfi.r128.M:file=loudness.txt",
        "ametadata=mode=print:key=lavfi.r128.I:file=average.txt",
        "ametadata=mode=print:key=lavfi.r128.true_peak:file=highest.txt",
        f"asetnsamples={round(RATE * STEP)}",
        "astats=metadata=1:reset=1:measure_overall=Peak_level:measure_perchannel=none",
        "ametadata=mode=print:key=lavfi.astats.Overall.Peak_level:file=peaks.txt",
    ]
    if info.audio[0].channels == 2:
        filters += [
            "ametadata=mode=delete", f"asetnsamples={RATE}",
            "astats=metadata=1:reset=1:measure_overall=none:measure_perchannel=RMS_level",
            "ametadata=mode=print:key=lavfi.astats.1.RMS_level:file=left.txt",
            "ametadata=mode=print:key=lavfi.astats.2.RMS_level:file=right.txt",
        ]
    listened = 0.0

    def progress(seconds: float) -> None:
        nonlocal listened
        listened = seconds
        on_progress(seconds)

    arguments = ["-map", "0:a:0", "-af", ",".join(filters)]
    try:
        with analyse(info.path, arguments, progress, should_stop) as (folder, errors):
            (silent, quiet, not_loud, loudness, average, highest, peaks, left, right,
             blocks) = (
                # FFmpeg only makes a list if it has something to put in it.
                file.read_text(encoding="utf-8") if file.exists() else ""
                for file in (folder / f"{name}.txt" for name in (
                    "silent", "quiet", "not_loud", "loudness", "average", "highest",
                    "peaks", "left", "right", "blocks"))
            )
    except MediaError:
        # The picture can still be checked, so report this and carry on.
        return SoundScan(info.duration or 0.0, info.frame_rate, had_errors=True)

    duration = info.duration or listened
    empty = SoundScan(duration, info.frame_rate)
    whole = _readings(average)[-1:]
    top = max(_readings(highest), default=0.0)  # as a share of the most a file can hold

    def sections(text: str, side: str = "") -> tuple[Section, ...]:
        return tuple(empty.section(*span) for span in _parse(text, side, duration))

    return SoundScan(
        duration, info.frame_rate,
        silent=sections(silent),
        left_quiet=sections(quiet, ".1"),
        right_quiet=sections(quiet, ".2"),
        left_not_loud=sections(not_loud, ".1"),
        right_not_loud=sections(not_loud, ".2"),
        sides=tuple(zip(_readings(left), _readings(right))),
        average=whole[0] if whole and whole[0] > NOTHING else None,
        highest=20 * log10(top) if top else None,
        loudness=_readings(loudness),
        peaks=_readings(peaks),
        surround=info.audio[0].channels > 2,
        had_errors=errors,
        ends=_end(blocks, duration),
    )


def _end(blocks: str, duration: float) -> float | None:
    """Where the last block of sound ends. Lines look like "frame:3 pts:3072 ..."."""
    starts = [int(line.partition("pts:")[2].split()[0]) / RATE
              for line in blocks.splitlines() if line.startswith("frame:")]
    if not starts:
        return None
    # The last block is as long as the one before it, or a little shorter.
    length = starts[-1] - starts[-2] if len(starts) > 1 else 0.0
    return min(starts[-1] + length, duration)


def _listen(level: int, file: str, each_side: bool = False) -> list[str]:
    """List every stretch that stays below a level."""
    return [
        f"silencedetect=noise={level}dB:duration={SHORTEST}:mono={int(each_side)}",
        f"ametadata=mode=print:file={file}",
        # Clear the labels, ready for the next level.
        "ametadata=mode=delete",
    ]


def _readings(text: str) -> tuple[float, ...]:
    """Read lines such as "lavfi.r128.M=-21.5". The other lines give the time."""
    return tuple(float(line.partition("=")[2]) for line in text.splitlines()
                 if line.startswith("lavfi."))


def _parse(text: str, side: str, duration: float) -> list[tuple[float, float]]:
    """Read lines such as "lavfi.silence_start=3.02".

    When each side is measured, the name ends in ".1" for left or ".2" for right.
    """
    spans = []
    start = None
    for line in text.splitlines():
        name, _, value = line.partition("=")
        if name == f"lavfi.silence_start{side}":
            start = max(float(value), 0.0)
        elif name == f"lavfi.silence_end{side}" and start is not None:
            spans.append((start, float(value)))
            start = None
    if start is not None:  # still silent when the video ended
        spans.append((start, duration))
    return spans
