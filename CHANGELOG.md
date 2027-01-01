# What changed in each version

The dates and downloads are on the [releases page](../../releases).

## Unreleased

**Finds more**

- **A picture that ends before the sound.** It says when the picture stops and when the sound stops.
  Before, 8 seconds of picture under 20 seconds of sound "matched" an assignment that asked for 0:20.
  Now the length of a video like that is never called a match.

**Safer**

- **A folder check says how many files it skipped,** if they could be videos. So does a saved report.
  Ordinary documents, photos and hidden files aren't counted.
- **A student's folder that can't be opened is listed,** with the reason. Before, it was left out of the
  list and the report.

**Fixed**

- A recording that doesn't store its length, as many web browsers make, showed "of 0:00", and every
  marker sat at the left.
- Closing the window in the same moment that a check ended could crash the app on its way out.

## 0.2.0

**Finds more**

- **Parts that are too quiet.** On videos it had never seen, it found 17 of 24 hidden quiet parts,
  where 0.1.0 found 12. The pass mark was 18, so [it missed by one](experiments/quiet_parts/README.md).
  Small drops in volume are still often missed.
- **More kinds of video in a folder,** such as .mpg and .m2ts. Before, a folder check skipped them
  without saying so.

**Safer**

- **A class list isn't lost by accident.** The app asks once before a list that isn't saved is
  replaced or closed, and a folder with no videos in it no longer wipes the list before it.
- **The Windows download no longer includes OpenSSL,** which the app never used.
- **You can tell which version you have.** "Help" says it, and so do a saved report and
  "Read me first".

**Fixed**

- The window could stay on "Checking" forever when the results couldn't be shown, such as for a
  slide show saved with less than one frame a second.
- The Enter key now opens a problem or a video in a list.
- The video details said that mono sound matched an assignment that asked for stereo.
- Choosing a re-exported file with the button now compares it with the last check, the same as
  dropping it.
- Two folders dropped together could list two videos under the same name.
- An unexpected error is explained in plain words.

**Not changed:** the other checks. The whole app hasn't been tested again since 0.1.0, so the
[results](docs/benchmarks.md) for black flashes, missing sound and loud parts are from that version.

## 0.1.0

The first public trial, for Windows and Mac.

- Finds black flashes, black screens and bars, missing sound, sound on one side, and parts that
  are much too loud or quiet.
- Checks a video against a teacher's assignment, a whole folder at once, and a new version against
  the last one.
- [Tested on 35 student videos](experiments/fair_test/README.md) with hidden mistakes. It found
  34 of 42 and did not pass its marks.
