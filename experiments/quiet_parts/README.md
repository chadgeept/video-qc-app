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
