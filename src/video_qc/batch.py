"""Checks many videos, one after another."""

import os
from collections.abc import Callable, Iterable
from pathlib import Path

from video_qc.core.assignment import Assignment
from video_qc.media.ffmpeg import Cancelled, MediaError
from video_qc.scan import Report, check_video

VIDEO_ENDINGS = (
    ".mp4", ".mov", ".m4v", ".mxf", ".mkv", ".avi", ".webm", ".mts", ".wmv")

Result = Report | str  # a string says why a video couldn't be checked


def find_videos(
    places: Iterable[str | Path], should_stop: Callable[[], bool] = lambda: False
) -> list[tuple[Path, str]]:
    """Find every video in some files and folders, with a name to show for each.

    Folders inside folders count too, because class downloads often have one for
    each student. The name then includes the folder.
    """
    found: dict[Path, str] = {}
    for place in map(Path, places):
        if not place.is_dir():
            found.setdefault(place, place.name)  # chosen by hand, so always try it
            continue
        for folder, inside, files in os.walk(place):
            if should_stop():
                raise Cancelled
            # Names that start with a dot are hidden files, which Macs make a lot of.
            inside[:] = [name for name in inside if not name.startswith(".")]
            for name in files:
                if name.lower().endswith(VIDEO_ENDINGS) and not name.startswith("."):
                    path = Path(folder, name)
                    found.setdefault(path, path.relative_to(place).as_posix())
    return sorted(found.items(), key=lambda item: item[1].lower())


def check_one(
    path: Path,
    on_progress: Callable[[float], None] = lambda fraction: None,
    should_stop: Callable[[], bool] = lambda: False,
    assignment: Assignment | None = None,
) -> Result:
    """Check one video. A file with a problem must not stop the ones after it."""
    try:
        return check_video(path, on_progress, should_stop, assignment)
    except Cancelled:
        raise
    except MediaError as error:
        return str(error)
    except Exception as error:
        return f"Something unexpected went wrong: {error}"
