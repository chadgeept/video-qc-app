# Experiment: short parts with sound on one side

An outside review found that the app missed this common mistake: a voice on one side for
less than 10 seconds, while the other side hisses faintly. An unused microphone input does
that. The app only counted a side as missing if it was nearly silent.

Could it catch these without flagging normal stereo?

## The rule, chosen on the practice material

A side is also missing when, for **2 whole seconds** or more:

- it is quieter than **-40 dB**, and
- it is at least **15 dB** below the other side, which can be heard.

Up to 5 seconds with nobody talking can come in between.

**Practice material:** *Tears of Steel* (12 minutes, stereo), 15 of the owner's videos, and
40 clips made with a computer voice called David. In the film, the sides were never more than
9 dB apart. In the owner's videos it was 2.5 dB, apart from one with a real mistake. The rule
found all 40 clips and gave no wrong warnings. Asking for 3 seconds instead of 2 found only 35.

## Decided before seeing any results

- **Mistakes to find:** 40 new clips with another voice, Zira, and seed 2. The voice is on
  one side for 3, 4, 6, 8 or 24 seconds, over hiss from -70 to -50 dB.
- **Sound that is fine:** the music and effects of *Sintel* (15 minutes, stereo), and 27
  of the owner's finished videos that were not used for practice.
- **To pass:**
  - find at least **38 of 40**, and
  - give **no** wrong warnings in *Sintel*, in the 27 videos, or in the rest of the clips.
- The real mistake that the owner already confirmed in one of the 27 has to be found.
- It is run once. If it fails, the rule doesn't go in.

## Result, run once

| | Needed | New rule | The app before |
|---|---|---|---|
| Clips found | 38 of 40 | **40 of 40** | 29 of 40 |
| Clips with hiss at -50 dB | | 10 of 10 | 0 of 10 |
| Wrong warnings in the clips | 0 | **0** | 0 |
| Wrong warnings in 27 finished videos | 0 | **0** | 0 |
| Wrong warnings in *Sintel* | 0 | **1** | 1 |

**One mark was missed.** The warning in *Sintel* is 1.1 seconds long, at 11:27. It comes from
the app's older check for a nearly silent side, and was there before. The new rule on its own
gives none in that film. The mark was written for the whole check, when it should have
compared the check before and after the change. It has been left as it was written, so the
choice to use the rule anyway was put to the owner, with this reason.

The mistake that the owner had confirmed was found, and it turned out to be longer. The app
used to say that it ended at 4:15. The quiet side starts to hiss there, and the voice stays on
the left until at least 4:22.

## What this does not prove

- **The clips are easy to tell apart.** They were made by the same script as the practice clips,
  with the same words, and the hiss is steady. Real rooms and cables are messier.
- **Hiss above -50 dB was not tried.** Above -40 dB it is not called missing, though 10 seconds
  of it can still be called lopsided.
- **A part under about 3 seconds can be missed** if the other side hisses, because only whole
  seconds count.
- *Sintel* was the version without voices. Only one film with voices was tried, for practice.
- The 27 videos have nearly the same sound on both sides, so they are an easy test of stereo.

## To run it again

The voices need Windows. Get `tears_of_steel_720p.mov` from
[here](https://download.blender.org/demo/movies/ToS/) and `sintel-m+e-st.flac` from
[here](https://download.blender.org/durian/movies/). The app needs a picture, so put
the second one behind any video first. The practice clips used David and seed 1.
