# Experiment: distorted sound, or just loud music?

The app warns when sound stays within 0.5 dB of the most a file can hold for a second. It
gave 8 of those warnings in one finished video. The owner listened and said it is loud, but
not distorted. Loud music is often made to stop just under the top.

Would a limit closer to the top still find distorted sound?

## Choosing the limit

120 practice clips were made from 14 finished videos, as described below. In the first 60,
all the clean ones stopped at the same level, which made one limit look better than it is.
The second 60 vary it:

| Limit | Distorted all through | Distorted in part | Loud but clean |
|---|---|---|---|
| -0.5 dB (before) | 20 of 20 | 20 of 20 | 8 of 20 |
| -0.3 dB | 20 of 20 | 20 of 20 | 1 of 20 |
| **-0.2 dB** | 19 of 20 | 20 of 20 | 1 of 20 |
| 0 dB | 19 of 20 | 19 of 20 | 0 of 20 |

At -0.4 dB, the owner's video still gets 6 warnings. So -0.3 dB only just clears it, and
**-0.2 dB** was chosen to leave some room.

## Decided before testing it

60 new clips of 12 seconds, from 27 other finished videos by the owner.

- **Distorted all through (20) and for 3 seconds (20):** turned up until the peaks are 12 or
  18 dB past the top, which cuts them off. A warning is needed for at least **18 of each 20**.
- **Loud but clean (20):** turned up by 6 or 9 dB with a limiter, which stops between -1 and
  0 dB. **3 at most** may get a warning.

All are saved as AAC at 128, 192 or 320 kb/s. "Much louder than the rest" counts as a
warning too.

## Result, run once

**It failed, so the app keeps the old limit.**

| | Needed | -0.5 dB (before) | -0.2 dB |
|---|---|---|---|
| Distorted all through | 18 of 20 | 20 | 18 |
| Distorted for 3 seconds | 18 of 20 | 20 | **17** |
| Loud but clean, with a warning | 3 at most | 8 | 2 |

- The new limit gives fewer wrong warnings, but misses 5 distorted clips of 40 that the old
  one finds. A miss is the worse mistake.
- One of the app's own tests failed with the new limit too: 3 seconds of a badly distorted
  tone got no "distorted" warning.
- **The old limit does better on real videos than on these clips.** In 41 finished videos
  it warned about 2. The owner said one was right, because its sound effects are too loud,
  and one was wrong. All the warnings in a video share one card once there are three.
- Clean clips were called clean because of how they were made. Nobody listened to them.

## To run it again

    python make_clips.py 403 FOLDER VIDEO [VIDEO ...]
    python score.py FOLDER -0.5 -0.2
