# Experiment: a second fair test of the whole app

How well do all the checks work together, on videos that the app has never seen? The first test
like this found 5 of the 7 mistakes that the app is meant to find. Many checks have changed since.

## Decided before seeing any results

- **Videos:** finished videos that the app has never checked, 16 if possible and at least 8. The
  owner says that they are fine, or writes down what is wrong with them first.
- **Mistakes:** a script adds them to half of the videos, chosen at random. Nobody sees which
  videos, what or when until the scoring. Nobody looks at `answers.json` before then.
- **All videos are saved again** the same way, at 1080p or smaller, so that nothing gives away
  which ones were changed.
- **What is added,** in equal numbers, each at a random size:

| Mistake | Size | App results that count as finding it |
|---|---|---|
| Black flash | 1 to 4 frames | `gap`, `covered_gap`, `long_black` |
| No sound | 1.5 to 4 seconds | `silence`, `silent_at_start`, `silent_at_end` |
| Sound on one side | 3 to 12 seconds | `only_left` or `only_right`, for the right side |
| Too loud | 12 to 18 dB up, 2 to 6 seconds | `too_loud`, `distorted` |
| Too quiet | 14 to 24 dB down, 6 to 15 seconds | `too_quiet` |

- **Where:** only where people would notice. A black flash needs a picture that isn't dark, and a
  sound mistake needs a part about as loud as usual on both sides. The script works this out
  itself, without the app's code.
- **Found** means that a result of the right kind overlaps the mistake, give or take 2 seconds.
- **A warning** is one card in the app's list. It is right if any place on it matches.
- **Spelling and other things that the app says it doesn't check** are listed, but not scored.

**To pass:**

| Measure | Pass mark |
|---|---|
| Mistakes found | At least 85% |
| Warnings that are right | At least 3 in 4 |
| Videos without added mistakes that get a wrong warning | At most 1 in 4 |

It is run once. The app isn't changed between adding the mistakes and the result. Both scores are
published: against the answers, and after the owner listens to each warning that didn't match.

## Rehearsal

The script was tried first on eight clips from the two free films that the app was built with. That
found a fault in the script, which was fixed. Those scores don't count, and the rules and
the app were not changed because of them.

## Judging the other warnings: decided before the owner heard any

The videos were not checked for mistakes before the test, because the owner didn't know of any.
So a warning that matches nothing in the answers could still be right. The owner looks at each
one, on a page made by `review.py`, and picks one answer:

- **Real mistake:** they would fix it. Only these are added to the right warnings.
- **On purpose:** the app noticed something real, but it was planned. Counted separately.
- **Wrong:** nothing is there, or nobody would notice.
- **Not sure:** counted separately, and never as right.

If a warning lists several places, one real mistake is enough. Some of the videos are versions of
the same film, so the same warning at the same time is judged once and counted for each. Both
scores are published, before and after.

## What this can't prove

- Added mistakes are cleaner than real ones, so real ones may be harder to find.
- With about 20 mistakes, the true rate could be well above or below the score.

## Run it

```
python experiments/fair_test/fair_test.py prepare FOLDER_OF_VIDEOS NEW_FOLDER
python experiments/fair_test/fair_test.py score NEW_FOLDER
python experiments/fair_test/review.py page RESULT.txt NEW_FOLDER
python experiments/fair_test/review.py count RESULT.txt ANSWERS.txt
```

If a video already has a problem, write it in `notes.csv`, next to the videos, before `prepare`:
`video,start,end,problem`, with times in seconds and one of `black flash`, `no sound`,
`left only`, `right only`, `too loud`, `too quiet` or `other`. Keep both folders out of the project.
