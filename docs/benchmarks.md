# Benchmarks

How well the checks work, measured the same way each time. Add new results instead
of replacing old ones, so that progress and setbacks both show.

## How we measure

- **Recall:** of the real problems in the video, how many did the app find? We care
  about this most, because a miss is worse than a false alarm.
- **Precision:** of the things the app reported, how many were real problems?

## Test video 1: made-up test pattern

60 seconds, 1920 x 1080, 30 fps, H.264 with stereo AAC sound. It contains ten
problems that were put in on purpose. The list below was worked out by measuring
the video, because it didn't come with one.

| Time | Problem | Baseline | With the one-sided check | With loudness |
|---|---|---|---|---|
| 0:05 to 0:08 | Black screen | Found | Found | Found |
| 0:12 to 0:15 | Frozen picture | Missed | Missed | Missed |
| 0:20 to 0:25 | Distorted sound | Missed | Missed | **Found** |
| 0:25 to 0:30 | No sound | Found | Found | Found |
| 0:30 to 0:35 | Sound only on the left | Missed | **Found** | Found |
| 0:35 to 0:40 | Left and right cancel out | Missed | Missed | Missed |
| 0:40 to 0:45 | Sound far too quiet | Missed | Missed | **Found** |
| 0:45 to 0:50 | Picture far too bright | Missed | Missed | Missed |
| 0:50 to 0:55 | Picture far too dark | Missed | Missed | Missed |
| 0:57 | One black frame | Found | Found | Found |
| | **Recall** | **3 of 10** | **4 of 10** | **6 of 10** |
| | **Precision** | **3 of 3** | **4 of 4** | **6 of 6** |
| | Time (middle of 3 runs) | 1.13 s | 1.36 s | 1.32 s |
| | Peak memory, without the window | 198 MB | 198 MB | 198 MB |

The baseline is the first version with only the black and silence checks.

**What this doesn't show:** a clean test pattern can't tell us about false alarms.
Real footage has dim scenes, still shots and quiet moments. The next step is a set
of real videos.

## First real videos

Tried by the project owner on 2026-12-26. The videos stay on
their computer.

| Videos | Result |
|---|---|
| 7 good ones | No false alarms |
| 1 with mistakes added on purpose | Missed sound that was far too loud, and far too quiet |

This is a small first sample. Next time, the known problems
should be written down with their times before running the app.

### With the loudness check

The same videos, checked for loudness problems only. The owner wrote down when the
mistakes happen before the check was built.

| Videos | Result |
|---|---|
| Too loud at about 0:12 | Found, at 0:11 |
| Too quiet at about 0:16 | Found, at 0:15 |
| 8 others, 7 of them called good by the owner | 1 loud moment flagged in 1 video. The owner still has to judge it |

The limits were chosen using these videos, so this shows that the check can work, not
how well it will do on new ones. Next, try videos that it has never seen.

## First test on unseen videos

Ten new videos on 2026-12-26. The owner wrote down what
was wrong with each one before seeing any results, and nothing in the app was changed
between the notes and the test. Eight videos were meant to be fine and two had mistakes.

| Video | Problem in the owner's notes | Result |
|---|---|---|
| 9 | Too loud at the beginning | Found |
| 9 | One black frame | Found |
| 9 | Sound only on the right in the back half | Found |
| 9 | Too quiet near the end | **Missed** |
| 10 | Black flash | Found. Reported as a 20-frame black screen, which was right: it was a fade |
| 10 | Sound on only one side in the first half | Found |
| 10 | The back half is too quiet | **Missed** |
| 10 | Spelling mistake in the text on screen | **Missed**. The app has no check for this |
| 1 | None noted at first. The owner later agreed that a sound effect is too loud | Found |

- **Recall:** 6 of 9 problems, or 6 of the 8 that the app is meant to find.
- **Precision:** 7 of 10 warnings were right. The three wrong ones are in video 10,
  where the app called the normal first half "much louder" instead of calling the
  second half too quiet.
- **These were first scored as 5 of 8 and 6 of 10,** using only the notes. They went up when the owner listened to
  video 1 again after seeing the warning, and called it debatable but probably too loud.
- The other 7 good videos had no warnings.

Why it missed the quiet parts: the limit of 27 dB was set using one mistake, where the
sound nearly disappeared. These parts are about 15 to 20 dB quieter, last for many
seconds and can still be heard. In video 10 the quiet part is more than half of the
video, so it also became the "usual" loudness that everything else was compared with.

### After the fix, on the same videos

Both quiet parts are now found, and the three wrong warnings in video 10 are gone. That
makes 8 of 9 problems found, and all 9 warnings right. **This is not a fair score**,
because the fix was made using these videos. The fair result is the one above, until the
app is tried on new videos.

## Second test on unseen videos

Six more videos on 2026-12-26, with the quiet part fix in place and nothing tuned on
them. None were meant to have mistakes. The owner noted that one opens and closes
quietly on purpose, and had no notes about the other five. The app was run before those
notes were written, but the owner had not seen the results.

- The quiet opening and ending were left alone, as they should be.
- 5 of the 6 videos had no warnings.
- **One false alarm:** a pause of 1.4 seconds between two louder parts, about 9 seconds before
  the end of the video with the quiet ending, was called much quieter than the rest.

This test only measures false alarms, because there were no mistakes to find. It says
nothing new about how many real problems the app misses.

The limit for short drops was then raised from 1 to 1.5 seconds, which clears that false
alarm. As before, that makes these six videos no use as a fair test of the new limit.

## Second fair test of the whole app

On 2026-12-30, with version 0.1.0 and 35 student videos that it had never seen. A script hid 42
mistakes at random. **It failed all three pass marks,** which were set first.

- **Recall:** 34 of 42. Black flashes, missing sound and one-sided sound were all found. Parts that
  were too loud were found 6 times in 8, and too quiet 2 in 8.
- **Precision:** 35 of 91 against the hidden mistakes, and 66 of 91 after the owner judged the rest.

[The experiment](../experiments/fair_test/README.md) has the rules, the raw result and what this
doesn't prove.

## A fix for quiet parts

On 2026-12-31, on finished videos that were not used to make the fix. It isn't in version 0.1.0.

- **Recall:** 17 of 24 hidden quiet parts. Version 0.1.0 finds 12 of the same 24. **The pass mark was 18,
  so it failed.**
- **New warnings that match nothing:** in 2 of 22 unchanged videos. Nobody has judged them.

[The experiment](../experiments/quiet_parts/README.md) has the two causes, the rule and the raw result.

## Frozen picture check

On 2026-12-27, with two free films instead of student videos. The pass mark was set first,
and nothing was changed after the test.

- **Recall:** 35 of 40 freezes that were put in at random times.
- **Wrong warnings:** 1 in 21 minutes of untouched film.
- **Time:** a 60-second 1080p video took 1.54 s instead of 1.07 s on the Mac mini (middle
  of 5 runs).

[The experiment](../experiments/frozen_picture/README.md) says what was missed and what
this doesn't prove.

**Then on 41 finished videos by the owner, the same day:** 21 warnings, and none was a real
freeze. A stricter version still gave 6, all wrong. It failed the pass mark set for it, so
the check was taken out of the app.

## Black bars, lopsided sound, and repeated warnings

On 2026-12-27, with the same two free films.

- **Black bars:** no wrong answers for 32 plain clips, 13 of rolling credits and 9 with a
  soft black backdrop. Of 160 clips with bars added, 148 were right, 11 were too dark to
  tell and 1 was measured wrong on one side. That one is now also called too dark to tell.
  These clips were used while building the check, so this is not a fair test on new videos.
- **Lopsided sound:** 20 of 20 planted mistakes, and no wrong warnings. This was a fair
  test, with the pass mark and the limits saved first.
- **Repeated warnings:** *Tears of Steel* got 29 sound warnings and *Sintel* got 34. Each
  now shows 3 cards or fewer for them, with every time listed.
- **Time:** a 60-second 1080p video takes 2.02 s instead of 1.81 s on the Mac mini (middle
  of 5 runs).

## Black flashes and planned fades

On 2026-12-27. The app had called two planned fades a black flash in the owner's finished
videos. Now short black with a smooth fade on both sides is only a note. The pass marks
were set first, and the rule was not changed after the test.

- **Recall:** 60 of 60 gaps that were put between clips, the same as before.
- **Wrong warnings:** 0 of 20 planned fades were called a flash, instead of 17.
- **Time:** a 60-second 1080p video takes 1.28 s to look through instead of 1.15 s on the
  Windows PC (middle of 5 runs).

[The experiment](../experiments/black_fades/README.md) says what this doesn't prove.

## Short parts with sound on one side

On 2026-12-27. The app had missed a voice on one side for less than 10 seconds when the other
side had a faint hiss.

- **Recall:** 40 of 40 clips made with a computer voice, instead of 29.
- **Wrong warnings:** none in 27 finished videos. One in 15 minutes of film, which the older
  part of the check also gave. The pass mark was zero, so that part was missed.

[The experiment](../experiments/short_one_sided/README.md) says what this doesn't prove.

## Sound warnings in finished videos

On 2026-12-27, the owner judged some of the sound warnings from 14 finished videos.

- **Sound on only one side:** both warnings were right, in one video. This is the first real
  mistake that the app found in a finished video.
- **As loud as it can go:** right in one video, and wrong in another, which was loud music.
- The warnings about quiet parts and silence have not been judged.

A limit that leaves loud music alone was tried, but it missed too much distorted sound, so
nothing was changed. See [the experiment](../experiments/loud_music/README.md).
