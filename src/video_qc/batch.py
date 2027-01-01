"""Checks many videos, one after another."""

import os
import sys
import traceback
from collections.abc import Callable, Iterable
from pathlib import Path

from video_qc.core.assignment import Assignment
from video_qc.media.ffmpeg import Cancelled, MediaError
from video_qc.scan import Report, check_video

# A video that is left out of a folder looks the same as one with no problems, so this
# list is long. A file that turns out not to be a video is listed with the reason.
VIDEO_ENDINGS = (
    ".mp4", ".mov", ".m4v", ".mxf", ".mkv", ".avi", ".webm", ".mts", ".wmv",
    ".m2ts", ".ts", ".mpg", ".mpeg", ".m2v", ".vob", ".3gp", ".3g2", ".flv", ".f4v",
    ".ogv", ".asf", ".dv", ".mod", ".tod")

# These are never a finished video, so nobody needs to hear that they weren't checked.
ORDINARY_ENDINGS = (
    # Documents, and an assignment for this app
    ".txt", ".rtf", ".pdf", ".doc", ".docx", ".odt", ".pages", ".md", ".html", ".htm",
    ".xls", ".xlsx", ".ods", ".csv", ".numbers", ".ppt", ".pptx", ".odp", ".key",
    ".gdoc", ".gsheet", ".gslides", ".epub", ".fountain", ".fdx", ".videoqc",
    # Pictures
    ".jpg", ".jpeg", ".png", ".gif", ".heic", ".heif", ".webp", ".bmp", ".tif", ".tiff",
    ".svg", ".psd", ".ai", ".dng", ".cr2", ".cr3", ".nef", ".arw",
    # Sound, captions and fonts
    ".mp3", ".wav", ".m4a", ".aac", ".aif", ".aiff", ".flac", ".ogg", ".opus", ".wma",
    ".srt", ".vtt", ".ttf", ".otf",
    # Projects, and the small files that editors and cameras make
    ".prproj", ".aep", ".drp", ".drt", ".fcpxml", ".wfp", ".veg", ".kdenlive", ".mlt",
    ".osp", ".cube", ".mogrt", ".pek", ".pkf", ".cfa", ".ims", ".xmp", ".thm", ".lrv",
    ".bak", ".tmp", ".log", ".ini", ".json", ".xml", ".db",
    # Everything else
    ".zip", ".rar", ".7z", ".dmg", ".pkg", ".exe", ".msi", ".lnk", ".url", ".webloc")

# A Mac shows these as one file, but they are folders full of an editor's own files.
LIBRARIES = (".fcpbundle", ".imovielibrary", ".photoslibrary", ".app")

UNEXPECTED = ("Something unexpected went wrong while checking this video. It may be a "
              "kind of file that Video QC can't read yet.")

LOCKED = ("This folder could not be opened, so any videos inside it were not checked. Check "
          "that you are allowed to open it, then try again.")

# Windows keeps this on every USB drive, and nobody is allowed to open it.
NOT_FOR_PEOPLE = ("System Volume Information",)

Result = Report | str  # a string says why a video couldn't be checked


def find_videos(
    places: Iterable[str | Path], should_stop: Callable[[], bool] = lambda: False,
    on_other: Callable[[Path], None] = lambda path: None,
) -> list[tuple[Path, str]]:
    """Find every video in some files and folders, with a name to show for each.

    Folders inside folders count too, because class downloads often have one for
    each student. The name then includes the folder. A folder that can't be opened is in
    the list too, or the videos in it would seem to be fine.

    on_other is told about each file that is left out and could be a video.
    """
    places = [Path(place) for place in places]
    # Two classes can both have an "ana.mp4", so say which folder each one is in.
    several = sum(place.is_dir() for place in places) > 1
    found: dict[Path, str] = {}
    for place in places:
        if not place.is_dir():
            found.setdefault(place, place.name)  # chosen by hand, so always try it
            continue
        top = place.parent if several else place

        def locked(error: OSError) -> None:
            path = Path(error.filename)
            found.setdefault(path, path.relative_to(top).as_posix()
                             if path != top else path.name)

        for folder, inside, files in os.walk(place, onerror=locked):
            if should_stop():
                raise Cancelled
            # Names that start with a dot are hidden files, which Macs make a lot of.
            inside[:] = [name for name in inside if not name.startswith(".")
                         and name not in NOT_FOR_PEOPLE]
            in_library = any(part.lower().endswith(LIBRARIES) for part in Path(folder).parts)
            for name in files:
                if name.startswith("."):
                    continue
                path = Path(folder, name)
                if name.lower().endswith(VIDEO_ENDINGS):
                    found.setdefault(path, path.relative_to(top).as_posix())
                # "Icon\r" is how a Mac keeps a folder's own icon.
                elif not (name.lower().endswith(ORDINARY_ENDINGS) or name == "Icon\r"
                          or in_library):
                    on_other(path)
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
        # A folder is only in the list if it could not be opened.
        return LOCKED if Path(path).is_dir() else str(error)
    except Exception as error:
        return explain_unexpected(error)


def explain_unexpected(error: Exception) -> str:
    """Plain words for an error that nobody planned for.

    Python's own words mean nothing to a student and can include a folder's full name, so
    they only go to whoever started the app from a terminal.
    """
    if sys.stderr is not None:  # the packaged app has nowhere to print
        traceback.print_exception(error, file=sys.stderr)
    return UNEXPECTED
