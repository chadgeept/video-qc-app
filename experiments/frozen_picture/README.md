# Experiment: finding a picture that freezes by mistake

A render error or a bad clip can make the picture stop while the sound carries on. Could
Video QC warn about that, without flagging title cards, photos and credits, which are
still on purpose?

## The idea

Only report a moving shot that stops and then carries on in the **same shot**. A photo or
title card normally starts with a cut or a fade from a different picture, so it should be
left alone.

## Decided before seeing any results

- **Videos:** two free films from the Blender Foundation, because no student work is
  used. *Tears of Steel* is filmed with real actors. *Sintel* is animated.
- **Practice:** the first 6 minutes of *Tears of Steel*, for choosing the rules.
- **Test:** the rest of *Tears of Steel* and all of *Sintel*, used once, after the rules
  are final. Both end with long credits.
- **Mistakes to find:** 40 freezes put in at random times, 20 from each film's test part.
  They last 0.5, 1 or 2 seconds. In half of them the video then carries on from where it
  stopped, and in the other half it jumps ahead, as if the frames in between were lost.
  Half are saved at high quality and half at low quality. Times inside the credits or
  within 5 seconds of a film's start or end are not used. A freeze that lands in a shot
  that was already still counts as missed.
- **To pass, on the test parts:**
  - find at least **28 of the 40** freezes, and
  - give at most **1 wrong warning** in the untouched films, which is about 20 minutes.

Why so strict about wrong warnings: this problem is rare, so nearly every warning on a
good video would be a wrong one. The check only goes into the app if it passes both.

## The rules, chosen on the practice material

A part of the video is reported when all of these are true:

- the picture stays the same for at least a third of a second,
- the shot was moving for half a second before it, and moves again for half a second after,
- it doesn't begin with a cut, which shows as a sudden jump, and
- it doesn't fade in or out. In a fade, the picture in the middle is the average of the
  pictures around it. Movement doesn't do that.

The first idea was to compare the pictures before and after the freeze, to see if they
were from the same shot. It found only 5 of 20, because a moving camera soon shows
something quite different. Looking for cuts and fades found 18 of the same 20.

| Practice material | Result |
|---|---|
| 40 freezes | 35 found |
| 48 clips with a photo or title that is still on purpose | None reported |
| 6 minutes of film, untouched | No warnings |

## Result on the test parts, run once

| | Needed | Result |
|---|---|---|
| Freezes found | 28 of 40 | **35 of 40** |
| Wrong warnings in 21 minutes of untouched film | 1 at most | **1** |

**It passed**, and the check was added to the app. The app's own version gives the same
answers on every clip, and still did after it was changed to keep small pictures instead
of reading parts of the video again. The rules and limits were not changed.

- *Tears of Steel*, with real actors: 20 of 20 found, and no wrong warnings.
- *Sintel*, animated: 15 of 20 found, and the one wrong warning.
- **The misses:** four are in shots that barely move or that already repeat frames. In
  the other, a cut comes just before the freeze.
- **The wrong warning:** a character walks out of a shot at 8:35. The camera doesn't move,
  so the empty background is still for half a second before the next cut.

## What this does not prove

- **No student videos were tried.** Phone footage, slideshows, stop motion and recordings
  of a computer screen could behave differently. A screen recording that scrolls and then
  stops may well be flagged by mistake.
- **The freezes were put in on purpose**, so real ones may look different. Both films run
  at 24 frames a second.
- **One wrong warning in 21 minutes is only just inside the limit.** With so little film,
  the true rate could be a good deal higher.
- A photo that cuts in after a very shaky shot can be flagged by mistake.
- **A very rough export can cause wrong warnings.** Found later: saved with the fastest,
  lowest-effort setting, the practice film got a wrong warning where a person stands almost
  still. That setting throws away tiny movements. Normal settings didn't, even at low
  quality. Some screen recorders and live streams work this way.
- A freeze right after a cut, at the start or end of the video, or during a fade is not
  reported.

## Second try: graphics that pause

The app was run on 14 finished videos by the owner, who makes them for work. It gave 18
freeze warnings in 5 of them. The owner said that all 15 warnings in two of the videos
were wrong: animated graphics that pause on purpose. These videos stay on the owner's
computer, so only numbers about them are recorded here.

**What was different:** in all 15, the movement shrank steadily to almost nothing before
it stopped. Animators call this easing. A mistake should stop in the middle of a movement.

**The new rule:** a stop is left alone if, in the quarter second before it, the movement
falls from each third to the next, ends at half or less of where it began, and the last
change is small.

**Decided before testing it.** The rule can only take warnings away, so the first question
is what it now misses.

- **Freezes:** 40 are put into 10 of the owner's videos with `make_freezes.py`, 4 in each,
  with seeds 201 to 210. Of the ones the old rules find, the new ones must still find at
  least **9 in 10**.
- **Wrong warnings:** both sets of rules are run on the owner's other finished videos,
  which this check has never seen. There must be at most **1 wrong warning in every 20
  minutes**. The owner decides which are wrong.

**Result, run once.** The rule was not changed afterwards.

| | Needed | Result |
|---|---|---|
| Planted freezes still found, of the 33 the old rules find | 30 | **31** |
| Wrong warnings in 24.7 minutes of videos it had never seen | 1 at most | **3** |

**It failed, so the check was taken out of the app.** The owner looked at all three, and
each was planned.

The other 3 warnings left in the first 14 videos were wrong too. The owner saw only a
normal cut there. So across all 41 videos the old rules gave 21 warnings and the new ones
give 6, and **not one was a real freeze**.

- The new rule also clears all 15 warnings it was made from. That proves little, because
  it was chosen by looking at them.
- It made no difference to the 27 videos it had never seen: both sets of rules gave the
  same 3 warnings. So those videos show how often the whole check is wrong, and not
  whether this rule works on other people's graphics.
- The two lost freezes happened to land just as the shot's own movement was dying down.
- Neither set of rules found 7 of the 40.

## To run it again

Get [Tears of Steel](https://download.blender.org/demo/movies/ToS/) and
[Sintel](https://download.blender.org/durian/movies/) in 720p. Both are free to use, from
the Blender Foundation. The practice seeds were 1 and 4 for freezes, and 2 and 3 for
stills. The test used seed 101 from 360 to 585 seconds, and seed 102 from 5 to 730.
