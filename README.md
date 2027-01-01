# Video QC

[![Tests](https://github.com/chadgeept/video-qc-app/actions/workflows/tests.yml/badge.svg)](https://github.com/chadgeept/video-qc-app/actions/workflows/tests.yml)

A desktop app that checks a finished video for mistakes before you turn it in or show it
to an audience.

It is made for high school students and teachers. It explains each problem in plain words,
plays the moment it happens, and says how to fix it. Videos stay on your computer, and are
never changed or uploaded.

**Why it exists:** small export mistakes are easy to miss on a laptop and hard to miss on a big
screen. A gap of one black frame, or a voice that only comes out of the left speaker, can get past
someone who has watched their own video fifty times.

**New here?** The [quick start](docs/quick_start.md) is one page for students and teachers.

![The results: the picture and timeline on the left, and what to fix on the right](docs/images/review.png)

<sub>Pictured: [*Tears of Steel*](https://mango.blender.org), (CC) Blender Foundation, used
under [CC BY 3.0](https://creativecommons.org/licenses/by/3.0/), with mistakes added on
purpose and the sound turned down a little.</sub>

**Status:** working trial, for Windows and Mac. It hasn't been tried in a classroom yet, but
there is [a plan](docs/classroom_trial.md) for that.

## Download

Get the zip for your computer from the [latest release](../../releases/latest). It's free, and
there is nothing else to install. The newest version is 0.2.1, and [this is what changed](CHANGELOG.md).
"Help" in the app says which version you have. If you have an older one, delete its folder before
you unzip the new one.

**Windows** (64-bit): choose the file that ends in `windows.zip`.

1. Right-click the zip and choose "Extract All". The app won't work from inside the zip.
2. Open the "Video QC" folder and double-click "Video QC".
3. Windows may say that it protected your PC. Choose "More info", then "Run anyway". If you can't
   see "Run anyway", this PC doesn't allow apps that aren't signed.

**Mac** (M1 or newer, with macOS 15 or newer): choose the file that ends in `mac.zip`.

1. Double-click the zip, then drag "Video QC" into your Applications folder.
2. Double-click it. Your Mac will say that it can't check the app. Close that message, and don't
   move the app to the Trash.
3. Open System Settings, then "Privacy & Security". Scroll down and choose "Open Anyway". Your Mac
   may ask for the password you log in with. On a Mac that someone else looks after, it asks for
   theirs.

**Why is there a warning?** The app isn't signed, which means that no company has checked who made
it. Signing costs money, and this is a free trial. Only continue if you downloaded it from this
page or got it from your teacher. School computers may block it, so ask your IT staff first.

## What it checks

| It looks for | Such as |
|---|---|
| Black flashes | A gap of a few frames between two clips |
| Black screens and black bars | Bars that don't match, or black on all four sides |
| Missing sound | Silence in the middle, a silent track or no track |
| A picture that ends too soon | 8 seconds of picture under 20 seconds of sound |
| Sound on one side | A microphone recorded only to the left or right |
| Loudness | Parts much louder or quieter than the rest, or as loud as a file can hold |
| Your assignment | Length, picture size, frame rate and more, if a teacher sets them |

**It can't catch everything.** It often misses parts that are only a little too quiet. It doesn't notice blurry
shots, a picture that freezes, spelling mistakes, or music that drowns out voices. Always watch your
video once more yourself.

## How well it works

**Latest test of the whole app:** version 0.1.0, on 35 student videos that it had never seen. Some
are versions of the same film, so they are fewer than 35 separate cases. A script hid 42 mistakes
in about half of them, at random, and nobody knew where until the app was scored.

| Hidden mistake | Found |
|---|---|
| Black flashes | **9 of 9** |
| Missing sound | **9 of 9** |
| Sound on one side | **8 of 8** |
| Parts that are too loud | 6 of 8 |
| Parts that are too quiet | **2 of 8** |
| **All** | **34 of 42 (81%)** |

**It didn't pass.** Three marks were set before the test, and it missed each one:

- Find 85% of the mistakes. It found 81%.
- Have 3 in 4 warnings be right. See "The warnings" below.
- Give a wrong warning on at most 1 in 4 of the videos that had no mistake added. It did on 10
  of 18, or 7 of 18 after the owner judged them.

Finding parts that are too quiet was the main weakness.

**Since version 0.2.0 it is better at finding quiet parts, but still not good enough.** On other videos it found
17 of 24, where version 0.1.0 found 12. The pass mark was 18, so [it missed by one](experiments/quiet_parts/README.md).
Small drops in volume are still often missed. Version 0.2.1 also notices a picture that ends before the
sound. Nothing else about the checks has changed since this test, and the whole app hasn't been tested
again.

**The warnings:** 35 of 91 matched a hidden mistake. The owner then judged the other 56:

- 31 were real mistakes that nobody had written down before the test.
- 18 were there on purpose. The owner noted that some of those fades and silences were planned, but
  not done well.
- 2 were wrong, and the owner wasn't sure about 5.

That makes 66 of 91 right (73%). The owner knew what the app had said when judging them, so 35 of 91
is the stricter number.

An earlier test on 10 videos found 5 of the 7 mistakes that the app is meant to find. It also missed a
spelling mistake, which it doesn't check for. Ideas that failed their tests were left out, such as finding
frozen pictures.

- [Results](docs/benchmarks.md), including what each test doesn't prove
- [Experiments](experiments), with the scripts to run them again
- [Decisions](docs/decisions.md), and the reasons behind them

## How it was made

The project owner is a professional videographer who is learning software development. They
chose what to build, supplied real videos, and judged which warnings were right. They worked in
Claude Code, where Claude, an AI assistant, wrote most of the code, suggested limits and ran the
tests. The app itself has no AI in it: it measures picture and sound with
[FFmpeg](https://ffmpeg.org).

What kept the AI's work honest:

- **Pass marks before results.** They were saved in Git before each experiment, and not moved
  after a near miss.
- **Real videos over test clips.** The frozen picture check passed on two films, then gave 21 wrong
  warnings on the owner's finished videos. It was taken out.
- **Fresh reviewers.** AI reviewers that hadn't seen the reasons behind the code looked for faults.
  Each claim was checked before anything changed.
- **Using the app.** Trying it by hand found things that hundreds of passing tests had missed.

## Use the app

1. Drop in your finished video, or choose one. The check starts by itself.
2. Pick a problem to see and hear where it is, why it matters and how to fix it.
3. Fix it in your editor and export again. Then choose "Check a new version" to see
   what is fixed.

![A corrected version, with a list of the three problems that are fixed](docs/images/fixed.png)

If a problem is there on purpose, open it and choose "Dismiss, it's fine". It stops
counting, and you can put it back. Open "Video details" for the picture size, frame rate
and format. Results are forgotten when you close the app, unless you save a report.

## Check a whole folder

Choose "Check a whole folder", or drop the folder on the window. Folders inside it are
checked too. You get one list, in name order, that shows which videos need a look. Pick
one to see its results, then go back to the list. You don't have to wait for the rest.

![A list of seven videos, five of which need a look](docs/images/folder.png)

If an assignment is open, every video is checked against it. A file that can't be read
is listed with the reason, and doesn't stop the others. If the folder has other files that could
be videos, such as one with no ending in its name, the app says how many it didn't check.

Choose "Save report" to keep the list as a web page that you can print or share. It has
students' names in it, so nothing is saved unless you choose to. If you close the app or check
another folder first, it asks once whether to save the list.

![A saved report that says what to fix in each video](docs/images/report.png)

## Set up an assignment

**Teachers:** on the first page, choose "Add an assignment", then "Make one for your
class". Set the length, picture size or shape, frame rate and sound you want, and leave
out anything that doesn't matter. You can also ask for a loudness, a highest peak, mono or stereo, and no black bars. Save
the file, then share it the way you share a handout.

**Students:** open the assignment file, or drop it on the window. Then check your
video as usual. The results say what matches and how to fix what doesn't.

The file ends in `.videoqc`. It holds only the assignment's name and settings, with
nothing about students or their videos. Open it again each time you start the app.

# For developers

## Setup (Windows)

You need Python 3.13 and FFmpeg installed. In PowerShell, go to the project folder first.
Then run these one at a time.

```
py -3.13 -m venv "$HOME\venvs\video-qc"
& "$HOME\venvs\video-qc\Scripts\python.exe" -m pip install -e ".[dev]"
```

The first line makes a private Python setup for this project. The second installs the
project and its test tool into it. Run the second line again whenever the project needs
something new.

To open the app, double-click `Open Video QC.bat`.

## Setup (Mac)

You need [Homebrew](https://brew.sh). In Terminal, go to the project folder first. Then
run these one at a time.

```
brew install python@3.13 ffmpeg
python3.13 -m venv ~/venvs/video-qc
~/venvs/video-qc/bin/python -m pip install -e ".[dev]"
```

To open the app, run `~/venvs/video-qc/bin/video-qc`.

The commands below are written for Windows, from the project folder. On a Mac, use
`~/venvs/video-qc/bin/python` in place of the `python.exe` path.

## Run the tests

```
& "$HOME\venvs\video-qc\Scripts\python.exe" -m pytest
```

They make their own small clips, so no student videos are needed. GitHub runs the same tests
on Windows and Mac for every change, as `.github/workflows/tests.yml` tells it to.

## How the code is laid out

| Folder | What it does |
|---|---|
| `src/video_qc/media` | Runs FFmpeg and measures the picture and sound |
| `src/video_qc/checks` | Decides which measurements are a problem, one file for each check |
| `src/video_qc/core` | What a finding and an assignment are, and comparing specs |
| `src/video_qc/ui` | The window. `wording.py` holds the words for each problem |
| `experiments` | Tests of ideas, including those that failed |
| `packaging` | Builds and checks the Windows and Mac apps |

## Use the command line

Give it a video to read its specs. To compare them with what you expect, add any of these.
To look for picture and sound problems, add `--scan`.

```
& "$HOME\venvs\video-qc\Scripts\python.exe" -m video_qc "C:\path\to\video.mov" --resolution 3840x2160 --fps 23.976 --sample-rate 48 --scan
```

Each spec is marked "met", "NOT MET", or "REVIEW" when the file can't settle it,
such as a frame rate that may be variable.

Black mid-video is marked "REVIEW", even if it is one frame. Flashes of up to 5
frames are listed first, as likely gaps between clips. That includes flashes
behind a caption or logo. If the picture fades smoothly into and out of such short black,
it is only a "note". Longer black is listed as a possible fade.

One second or more with no sound at all is marked "REVIEW", and so is a video with
a silent sound track or none.

Sound that is much louder or quieter than the rest, or as loud as a file can hold, is
marked "REVIEW" too. Pauses between lines are not reported.

A second or more of sound from only the left or right side is also marked "REVIEW", and so
is sound that is much louder on one side for ten seconds or more. If the other side has a
faint hiss, a part under about 3 seconds can be missed. Surround sound gets a "note" that says
its sides weren't compared.

A picture that ends a second or more before the sound is marked "REVIEW".

Black bars are only a "note" if they match, because many films have them on purpose. Bars
that don't match, or black on all four sides, are marked "REVIEW".

Black at the very start or end is only a "note". So is silence there, up to 5
seconds. Timecodes count from 00:00:00:00.

## Build the Windows app

This makes a zip that runs on a Windows PC without Python or FFmpeg installed.

First, download [this FFmpeg copy](https://github.com/FFmpeg-Builds/FFmpeg-Builds/releases/download/autobuild-2026-11-30-12-45/ffmpeg-n9.1-7-gb19b76de55-win64-lgpl-shared-9.1.zip)
and unzip it. The build only accepts these exact files, because their license lets us share them
and `packaging/licenses` describes them. It also needs Python 3.13.17 and the Qt version that
`packaging/build_windows.py` names.

Install the packaging tool once, then build:

```
& "$HOME\venvs\video-qc\Scripts\python.exe" -m pip install -e ".[package]"
& "$HOME\venvs\video-qc\Scripts\python.exe" packaging\build_windows.py --ffmpeg "C:\path\to\the\unzipped\folder"
```

The zip goes in `video-qc-builds` in your home folder, and the build prints its fingerprint
(SHA-256). Then check it the way a student would use it, with Python and FFmpeg hidden from it.
The app's windows open on a hidden desktop, so they stay out of your way:

```
powershell -ExecutionPolicy Bypass -File packaging\check_windows.ps1
```

The check starts by naming the zip, its fingerprint and its version. Make sure that they are
the ones you just built. To check a zip somewhere else, add `-Zip` and its path.

## Build the Mac app

This makes a zip that runs on a Mac with an Apple chip and macOS 15 or newer, without
Python or FFmpeg installed. Do it on a Mac, from the project folder.

First, download these into one folder. The script only accepts these exact files:

- [Python 3.13.17](https://www.python.org/ftp/python/3.13.17/python-3.13.17-macos11.pkg)
  (don't open it, because it doesn't need installing)
- [FFmpeg 9.1, source code](https://ffmpeg.org/releases/ffmpeg-9.1.tar.xz)
- [dav1d 1.6.0, source code](https://downloads.videolan.org/pub/videolan/dav1d/1.6.0/dav1d-1.6.0.tar.xz)

Then get ready. You only need to do this once, and it takes a minute or two:

```
bash packaging/prepare_mac.sh ~/Downloads
```

Build the app, then check it the way a student would use it. Its window shows for a few
seconds:

```
~/video-qc-builds/python-mac/venv/bin/python packaging/build_mac.py
bash packaging/check_mac.sh
```

The zip goes in `video-qc-builds` in your home folder.

## Make a release

1. Change the version in `src/video_qc/__init__.py`, and say what changed in `CHANGELOG.md`
   and under "Download" above.
2. Run the tests, then build and check the app on Windows and on a Mac.
3. On GitHub, draft a release with both zips, and the source code of FFmpeg and dav1d that
   `packaging/licenses/About.txt` and `packaging/mac/About.txt` promise. Give each zip's
   fingerprint in the notes.
4. Publish it as a full release, not a pre-release. The download link in this README only
   follows full releases.

## License

The code has the [MIT license](LICENSE), so you can use, change and share it if you keep the
copyright notice. The film in the pictures has [its own license](https://creativecommons.org/licenses/by/3.0/).
The apps also include FFmpeg, Qt and Python, which have theirs, listed for
[Windows](packaging/licenses/About.txt) and [Mac](packaging/mac/About.txt).
