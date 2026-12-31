"""Starts FFmpeg's programs the same way everywhere."""

import subprocess
import sys
import tempfile
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from pathlib import Path
from threading import Event, Thread

# On Windows, this stops a black console window from popping up.
NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)

# On Windows, this lets a video play smoothly while others are being checked. With nothing
# else going on, checking is just as fast.
GIVE_WAY = getattr(subprocess, "BELOW_NORMAL_PRIORITY_CLASS", 0)

MICROSECONDS = 1_000_000


class MediaError(Exception):
    """Something went wrong with a video. The message is ready to show."""


class Cancelled(Exception):
    """The person asked to stop."""


def find_program(name: str) -> str:
    """The packaged app uses its own copy. Otherwise, use the one installed."""
    if getattr(sys, "frozen", False):  # set by PyInstaller in the packaged app
        ending = ".exe" if sys.platform == "win32" else ""
        return str(Path(sys._MEIPASS, "ffmpeg", name + ending))
    return name


def start(command: list[str], **options) -> subprocess.Popen:
    """Start ffmpeg or ffprobe, and return straight away."""
    name, *arguments = command
    try:
        return subprocess.Popen(
            [find_program(name), *arguments], stdin=subprocess.DEVNULL,
            creationflags=NO_WINDOW | GIVE_WAY, **options
        )
    except FileNotFoundError:
        if getattr(sys, "frozen", False):
            message = "Part of Video QC is missing. Unzip the app again, then reopen it."
        else:
            message = "FFmpeg was not found. Install FFmpeg, then open this app again."
        raise MediaError(message) from None


def stop(process: subprocess.Popen) -> None:
    """Stop a program, along with anything it started.

    Some Windows installers, such as Chocolatey, put a small stand-in in front of
    FFmpeg. Stopping only the stand-in would leave the real FFmpeg running.
    """
    if sys.platform == "win32":
        subprocess.run(
            ["taskkill", "/F", "/T", "/PID", str(process.pid)],
            stdin=subprocess.DEVNULL, capture_output=True, creationflags=NO_WINDOW,
        )
    process.kill()  # does nothing if it has already stopped


@contextmanager
def stoppable(process: subprocess.Popen, should_stop: Callable[[], bool]) -> Iterator[None]:
    """Stop a program as soon as it is asked for, even if it has gone quiet.

    A file on a network drive can keep FFmpeg waiting without a word, so asking only
    when it says something would leave the person waiting too.
    """
    finished = Event()

    def watch() -> None:
        while not finished.wait(0.1):
            if should_stop():
                stop(process)
                return

    watcher = Thread(target=watch, daemon=True)
    watcher.start()
    try:
        yield
        process.wait()
    except BaseException:
        stop(process)
        raise
    finally:
        finished.set()
        watcher.join()
    if should_stop():
        raise Cancelled


@contextmanager
def analyse(
    path: Path,
    arguments: list[str],
    on_progress: Callable[[float], None],
    should_stop: Callable[[], bool],
) -> Iterator[tuple[Path, bool]]:
    """Run FFmpeg over a video without making a new one.

    Gives the temporary folder where the filters wrote their lists, and whether
    FFmpeg had trouble reading the file. The folder is removed afterwards.

    About twice a second, on_progress is told how many seconds are done. should_stop is
    asked whether to give up, from another thread.
    """
    command = [
        "ffmpeg", "-nostdin", "-v", "error", "-nostats", "-progress", "pipe:1",
        "-noautorotate", "-i", str(path), *arguments, "-f", "null", "-",
    ]
    # Windows can hold on to a file for a moment, and that should never spoil a
    # result.
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder:
        # Errors go to a file, because waiting on two streams at once can make a
        # program get stuck.
        with open(Path(folder, "errors.txt"), "wb") as errors:
            with start(
                command, stdout=subprocess.PIPE, stderr=errors, cwd=folder,
                encoding="utf-8", errors="replace",
            ) as process, stoppable(process, should_stop):
                for line in process.stdout:
                    seconds = _progress(line)
                    if seconds is not None:
                        on_progress(seconds)
            had_errors = Path(errors.name).stat().st_size > 0
        if process.returncode != 0:
            raise MediaError(f"Could not scan {path.name}. It may be damaged.")
        yield Path(folder), had_errors


def _progress(line: str) -> float | None:
    """Read "out_time_us=1500000", which means 1.5 seconds are done."""
    name, _, value = line.strip().partition("=")
    if name == "out_time_us" and value.isdigit():
        return int(value) / MICROSECONDS
    return None
