# Experiment: sound that is lopsided, or cancels itself out

The app finds sound that is missing on one side. Two related mistakes get past it:

- **Lopsided:** both sides can be heard, but one is much louder.
- **Cancelling:** one side is upside down compared with the other. It sounds odd on
  headphones and can vanish on a phone, which adds the two sides together.

Could the app warn about them without flagging normal stereo?

## Decided before seeing any results

- **Sound:** *Tears of Steel* (stereo) and *Sintel* (surround, mixed down to stereo).
- **Practice:** the first 6 minutes of *Tears of Steel*, for choosing the limits.
- **Test:** the rest of *Tears of Steel* and all of *Sintel*, used once.
- **Mistakes to find:** 40 clips of 30 seconds from the test parts, saved as AAC. In 20,
  one side is turned down by 14 dB for 12 seconds or for the whole clip. In the other 20,
  one side is turned upside down in the same way.
- **To pass, each check on its own:**
  - find at least **16 of its 20** mistakes, and
  - give **no** wrong warnings in the untouched films, about 21 minutes, or in the clips
    with the other mistake.

None are allowed because sound checks already gave these two films many warnings.

## The limits, chosen on the practice material

Ten seconds are judged at a time, because stereo moves around.

- **Lopsided:** one side is 7 dB or more louder than the other. The practice film never
  went past 3.3 dB, and the planted mistakes were all above 10.
- **Cancelling:** what differs between the sides is 5 dB or more stronger than what they
  share. The practice film never went past 3.0 dB, and most planted mistakes were above 7.

On the practice clips, that finds 12 of 12 lopsided ones and 9 of 12 that cancel. The other
three have very wide stereo, which hides it.

## Result on the test parts, run once

| | Needed | Lopsided | Cancelling |
|---|---|---|---|
| Mistakes found | 16 of 20 | **20 of 20** | **13 of 20** |
| Wrong warnings, in 21 minutes of film and the other clips | 0 | **0** | **0** |

**Lopsided passed, and was added to the app.** The app gives the same answers.

**Cancelling failed, so it was not.** It found all 10 in *Sintel*, but 3 of 10 in *Tears of
Steel*, mostly missing music with very wide stereo. A looser limit would start to flag
sound that is fine.

## What this does not prove

- **No student videos were tried**, and neither was music that is mixed to one side on
  purpose, as some older songs are.
- **The planted mistakes are 14 dB.** One between 7 and 10 dB is likely to be found less
  often, and one under 7 dB isn't meant to be.
- One that lasts less than 10 seconds may be missed, and so is every one in a video that is
  shorter than that.

## To run it again

Get the films as described in [the frozen picture experiment](../frozen_picture/README.md).
The practice seed was 1, from 5 to 360 seconds of *Tears of Steel*. The test used seed 301
from 360 to 725, and seed 302 from 5 to 880 seconds of *Sintel*.
