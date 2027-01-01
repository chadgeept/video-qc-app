"""The command line: connects the reader, the checks and the display."""

import argparse
import sys

from video_qc.checks import bars, black, ending, loudness, sides, silence
from video_qc.core.findings import Outcome, overall
from video_qc.core.specs import ExpectedSpecs, compare_specs
from video_qc.core.units import parse_frame_rate, parse_resolution, parse_sample_rate
from video_qc.display import format_comparison, format_findings, format_media_info
from video_qc.media.ffmpeg import MediaError
from video_qc.media.probe import read_media_info
from video_qc.scan import scan


def main(arguments: list[str] | None = None) -> int:
    """Run the tool.

    Returns 0 if all is well, 1 if something needs attention, or 2 if the file or
    the command could not be understood.
    """
    # Unusual characters in a file name should never crash the tool.
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(errors="replace")

    options = _build_parser().parse_args(arguments)
    try:
        return _check(options)
    except MediaError as error:
        print(f"Problem: {error}", file=sys.stderr)
        return 2


def _check(options: argparse.Namespace) -> int:
    info = read_media_info(options.video)
    print(format_media_info(info), flush=True)

    expected = ExpectedSpecs(options.resolution, options.fps, options.sample_rate)
    results = compare_specs(info, expected)
    checked = [result.name.lower() for result in results]
    if results:
        print(f"\n{format_comparison(results)}", flush=True)

    findings = []
    if options.scan:
        print("\nScanning every frame. This can take a while...", flush=True)
        findings, _ = scan(info)
        for name in (black.NAME, bars.NAME, ending.NAME, sides.NAME, silence.NAME,
                     loudness.NAME):
            found = [finding for finding in findings if finding.check == name]
            checked.append(name.lower())
            print(f"\n{format_findings(name, found, info)}")

    if not checked:
        return 0
    result = overall([*results, *findings])
    print(f"\nResult: {result.value} (checked: {', '.join(checked)})")
    return 0 if result is Outcome.PASS else 1


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="video_qc",
        description="Show the specs of a finished video export, and compare "
        "them with the ones you expect. Any spec you leave out is not judged.",
    )
    parser.add_argument("video", help="path to the video file")
    parser.add_argument(
        "--resolution", type=_friendly(parse_resolution), help="such as 1920x1080"
    )
    parser.add_argument(
        "--fps", type=_friendly(parse_frame_rate), help="such as 23.976"
    )
    parser.add_argument(
        "--sample-rate", type=_friendly(parse_sample_rate), help="in kHz, such as 48"
    )
    parser.add_argument(
        "--scan", action="store_true", help="look for black frames, black bars and "
        "sound problems"
    )
    return parser


def _friendly(parse):
    """Make argparse show our own message when a value can't be understood."""

    def convert(text: str):
        try:
            return parse(text)
        except ValueError as error:
            raise argparse.ArgumentTypeError(str(error)) from None

    return convert
