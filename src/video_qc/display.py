"""The display: turns readings and results into text a person can read."""

from fractions import Fraction

from video_qc.core.findings import Finding, Outcome, Section
from video_qc.core.specs import SpecResult
from video_qc.core.timecode import timecode
from video_qc.core.units import format_rate, format_resolution, format_sample_rate
from video_qc.media.probe import AudioInfo, MediaInfo

CODEC_NAMES = {
    "h264": "H.264",
    "hevc": "H.265 (HEVC)",
    "prores": "ProRes",
    "dnxhd": "DNxHD/DNxHR",
    "av1": "AV1",
    "aac": "AAC",
    "mp3": "MP3",
    "pcm_s16le": "PCM 16-bit",
    "pcm_s16be": "PCM 16-bit",
    "pcm_s24le": "PCM 24-bit",
    "pcm_s24be": "PCM 24-bit",
}


def format_media_info(info: MediaInfo) -> str:
    rows = [
        ("Resolution", format_resolution(info.width, info.height)),
        ("Frame rate", _frame_rate(info)),
        ("Duration", format_duration(info.duration)),
        ("Video codec", _video_codec(info)),
    ]
    if not info.audio:
        rows.append(("Audio", "none"))
    for number, track in enumerate(info.audio, start=1):
        label = "Audio" if len(info.audio) == 1 else f"Audio {number}"
        rows.append((label, _audio(track)))

    lines = [info.path.name]
    lines += [f"  {label + ':':<13}{value}" for label, value in rows]
    return "\n".join(lines)


def format_comparison(results: list[SpecResult]) -> str:
    words = {
        Outcome.PASS: "met",
        Outcome.REVIEW: "REVIEW",
        Outcome.FAIL: "NOT MET",
    }
    lines = ["Compared with your specs"]
    for result in results:
        line = f"  {result.name + ':':<13}{words[result.outcome]}"
        if result.outcome is not Outcome.PASS:
            line += f" (expected {result.expected}, found {result.actual})"
        lines.append(line)
    return "\n".join(lines)


def format_findings(check: str, findings: list[Finding], info: MediaInfo) -> str:
    if not findings:
        return f"{check}: none found"
    lines = [check]
    for finding in findings:
        label = "note" if finding.outcome is Outcome.PASS else finding.outcome.value
        line = f"  {label:<8}"
        if finding.section:
            line += f"{_place(finding.section, info)}  "
        lines.append(line + finding.message)
    return "\n".join(lines)


def _place(section: Section, info: MediaInfo) -> str:
    """Where a section starts and how long it is."""
    rate: Fraction | None = info.frame_rate
    if rate is None or info.may_be_variable or rate < 1:
        # Timecode needs a steady frame rate, so show clock time instead.
        start = format_duration(section.start)
    else:
        start = timecode(section.start_frame, rate)
    frames = "1 frame" if section.frames == 1 else f"{section.frames} frames"
    return f"{start}  {frames} ({section.end - section.start:.2f} s)"


def format_duration(seconds: float | None) -> str:
    if seconds is None:
        return "unknown"
    tenths = round(seconds * 10)
    minutes, tenths = divmod(tenths, 600)
    hours, minutes = divmod(minutes, 60)
    return f"{hours:02}:{minutes:02}:{tenths // 10:02}.{tenths % 10}"


def _frame_rate(info: MediaInfo) -> str:
    if info.frame_rate is None:
        return "unknown"
    text = format_rate(info.frame_rate)
    return f"{text} on average (may be variable)" if info.may_be_variable else text


def _video_codec(info: MediaInfo) -> str:
    name = CODEC_NAMES.get(info.video_codec, info.video_codec)
    if info.video_codec == "prores" and info.video_profile:
        return f"{name} {info.video_profile}"
    return name


def _audio(track: AudioInfo) -> str:
    channels = {1: "mono", 2: "stereo"}.get(
        track.channels, f"{track.channels} channels"
    )
    codec = CODEC_NAMES.get(track.codec, track.codec)
    return f"{codec}, {channels}, {format_sample_rate(track.sample_rate)}"
