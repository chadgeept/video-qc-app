# Experiment: a fade through black, or a mistake?

The app calls up to 5 frames of black a black flash and says "Fix this". On 14 finished
videos by the owner it did that twice. The owner said both were planned: the picture fades
to black and straight back out, to show a graphic.

**What was different:** in both, the brightness changed a little with every frame, for 9
frames or more on each side. In a real flash it changes all at once.

**The new rule:** short black is only a note if the picture fades smoothly on both sides.
If it cuts on either side, it is still a black flash, because clips can fade and still
have a gap after them.

## Decided before testing it

A missed flash is worse than a wrong warning, so most of the test is about misses. The
clips are made from 27 other finished videos by the owner. The rule was not made from them.

- **Real gaps:** 60 joins with 1 to 3 frames of black. 40 have cuts on both sides, 10 fade
  out first, and 10 fade in afterwards. Of the ones the old rule finds, the new one may
  lose **1 at most**.
- **Planned fades:** 20 joins that fade on both sides, over 6 to 24 frames. **2 at most**
  may still be called a black flash.
- **The 27 videos as they are:** the owner judges every warning that goes away. **None** of
  them may be a real mistake.

## Result, run once

The rule was not changed afterwards. **It passed.**

| | Needed | Result |
|---|---|---|
| Real gaps still found, of the 60 the old rule finds | 59 | **60** |
| Planned fades still called a black flash, of 20 | 2 at most | **0** (17 before) |
| Real mistakes among warnings that went away in the 27 videos | 0 | **0**, but see below |

- **The last one proves nothing.** Neither rule found a black flash in those 27 videos, so
  there was no warning to go away.
- One warning did go away in a practice video that the owner broke on purpose. Its
  brightness goes down in 15 even steps and back up in 15, like the two planned fades. The
  owner has still to say if it was planned. A real gap in the same video is still found.
- The fades were made with FFmpeg and get darker by the same amount every frame. Editors
  can make other kinds, and fades shorter than 6 frames were not tested.

## To run it again

    python make_joins.py 301 FOLDER VIDEO [VIDEO ...]
    python score.py FOLDER
