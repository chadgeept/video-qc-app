# Experiment: finding parts that are too quiet

The second fair test hid 8 parts that were too quiet, and the app found 2. Why, and can it do better
without more wrong warnings?

## One cause, found before changing anything

The app averages the loudness over 3 seconds, so that gaps between words don't matter. Then it asks for 5
quiet seconds in a row. But the average is pulled up near both ends of a quiet part, so about 3 seconds are
lost. A part has to last about 8 seconds, not 5.

Clips with a computer voice, 6 for each size, show it:

| Quieter by | 6 s | 7.5 s | 9 s | 12 s |
|---|---|---|---|---|
| 14 dB | 0 of 6 | 0 of 6 | 6 of 6 | 6 of 6 |
| 18 dB | 0 of 6 | 2 of 6 | 6 of 6 | 6 of 6 |
| 22 dB | 0 of 6 | 1 of 6 | 6 of 6 | 6 of 6 |

That can only explain 2 of the 6 misses. The other 4 lasted 9 to 15 seconds, so there is another cause.

## Decided before trying any fix

- **Practice:** the 35 videos from the fair test, which can't be used for a fair test again. Only their
  loudness readings are used, collected by `collect.py`. They have no sound, picture or names in them.
- **Test:** finished videos that were not used to choose the new rule, with 24 quiet parts hidden by a
  script, 14 to 24 dB down for 6 to 15 seconds. It is run once.

**To pass:**

| Measure | Pass mark |
|---|---|
| Hidden quiet parts found | At least 18 of 24 |
| Unchanged videos with a wrong "too quiet" warning that version 0.1.0 didn't give | At most 1 in 8 |
| Mistakes in the project's tests that were found before | All still found |

A person judges the new warnings, in the same way as for the fair test.

## The other cause

Each part was compared with the usual loudness of the whole video. But every video has louder and quieter
parts. When one that is a little louder than usual is turned down 16 dB, its words still poke above the
limit, and the average with them.

## The new rule

A mistake gives itself away by dropping suddenly, then jumping back. So a part of 5 to 30 seconds is now also
reported when, on both sides:

- ordinary moments outside are at least 8 dB above the louder moments inside, and
- ordinary moments outside are at least 12 dB above ordinary moments inside.

It must also be below the video's usual loudness, or the normal part between two loud mistakes would count. The older
rules stay, so nothing that was found before is lost.

## On the practice material

These are not fair scores, because the rule was chosen using them.

| | Version 0.1.0 | New rule |
|---|---|---|
| The 8 hidden parts in the fair test | 2 | 6 |
| Computer voice, 6 to 12 seconds, 3 sizes | 39 of 72 | 72 of 72 |
| New warnings in the 35 videos that match nothing | | 0 |
| Warnings in the two free films | 23 | 24 |

- 76 settings were tried. A middle one was chosen, not the one with the best score.
- Both parts that are still missed are in one video.
- An older test failed at first, because a steady 9 dB change was reported. The rule was
  changed, not the test. That is where the 12 dB above comes from.

## Result, run once on 2026-12-31

On finished videos that were not used to choose the rule, on the owner's Windows PC. The raw output is in
`result.txt`. It was copied from a chat, so the version of the code is what the instructions asked for, and
was not recorded in the output.

| Measure | Pass mark | Result |
|---|---|---|
| Hidden quiet parts found | 18 of 24 | **17 of 24. Failed, by one** |
| Unchanged videos with a new warning that matches nothing | At most 1 in 8 | 2 of 22. Passed |
| Mistakes in the project's tests | All still found | Passed |

**It failed, and the mark stays where it was.**

| Turned down by | Version 0.1.0 | New rule |
|---|---|---|
| 19 to 24 dB | 9 of 11 | 11 of 11 |
| 14 to 18 dB | 3 of 13 | 6 of 13 |
| **All** | **12 of 24** | **17 of 24** |

- It is better than version 0.1.0, which found 12. Everything that 0.1.0 found is still found.
- Smaller drops are the weak spot: more than half of those from 14 to 18 dB are missed. The split
  by size was made after seeing the result, so it is a clue and not a test.
- Nobody has judged the two new warnings. They could be real.
- The test on these videos can't be repeated. Another change needs different videos.

## Run it

The new rule is in version 0.2.0. The script scores it next to the rules from 0.1.0.

```
python experiments/quiet_parts/quiet_test.py prepare FOLDER_OF_VIDEOS NEW_FOLDER
python experiments/quiet_parts/quiet_test.py score NEW_FOLDER
```
