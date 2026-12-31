# Experiment: finding spelling mistakes in on-screen text

Could Video QC warn a student about a typo in a title or credit, without sending the
video anywhere? This is a test of the idea. Nothing here is part of the app.

**Answer: not yet.** It passed on made-up title cards, then failed on real videos, where
it wrongly flagged something in 13 of 15. A second try, checking only text that stays
still, had no wrong flags in 13 new videos, but missed both typos found in them by
reading the results. It was not added to the app.

## Decided before seeing any results

- **What is tested:** the text reader and spelling dictionary that come with Windows.
  They run on the computer and add nothing to the size of the app.
- **Cards:** made-up titles, credits, captions and name tags, saved as compressed video.
  About a quarter of the correct ones have names, slang, brands or other languages, as
  student films do. No real student work is used.
- **Practice cards** (14 with a typo, 26 correct) are for choosing the rules.
- **Test cards** (24 with a typo, 36 correct) are used once, after the rules are final.
- **To pass, on the test cards:**
  - find at least **16 of the 24** typos, and
  - wrongly flag at most **1 of the 36** correct cards.

Why so strict about false alarms: a video might have five cards. If 1 correct card in 36
is flagged, about 1 good video in 8 gets a wrong warning. At 3 in 36 it is 1 in 3, and
people would stop reading the warnings.

A typo only counts as found if the misspelled word itself is flagged.

## The rules, chosen on the practice cards

Each card is read five ways: as it is, smaller, smaller in gray, with light and dark
swapped, and with only the brightest parts kept. A word is flagged when at least 3 of
the 5 readings agree on it, it has four letters or more, and a real word is at most two
changes away. Needing 3 instead of 1 took wrong flags from 5 of 26 cards to none, and
still found 12 of 14 typos.

## Result on the test cards, run once

| | Needed | Result |
|---|---|---|
| Typos found | 16 of 24 | **18 of 24** |
| Correct cards wrongly flagged | 1 of 36 at most | **0 of 36** |

**It passed.** One wrong word was also flagged on a card that had a typo: "Direc", from
"Assistent Director" in a thin font. The pass mark only counted correct cards, so this
didn't change the result, but a student would have seen it.

What it missed:

- **All 4 typos in the handwriting-style font.** Three could not be read. The fourth,
  "SPRIT", was read correctly, but it is a real word (part of a sailing boat).
- **2 of 4 in the thin typewriter font** over a busy picture.
- It found all 16 in the four plainer styles.

## What this does not prove

- **None flagged in 36 is a small test.** The true rate could still be as high as about
  1 in 12.
- **The cards were made up** by the same AI assistant that wrote the rules. Real
  projects have moving titles, stranger fonts, and more slang and names.
- **Only title cards were tested.** Real shots have words on shirts, signs and screens,
  which the student can't fix. Those could cause many false alarms.
- **Typos that make another real word** can't be found this way, such as "form" for
  "from".
- **Only Windows, and only English.** Macs have their own reader and dictionary, which
  need the same test.

## Real videos: decided before seeing any results

The same rules, unchanged, on the project owner's own videos, with their permission. One
frame a second is read, so scenery counts too. Everything stays on their computer, and
only numbers are written here.

- **To pass:** at most **1 video in 8** has a word flagged that isn't a typo.
- The owner decides whether a flagged word is really a typo.

## Result on real videos

**It failed: 13 of 15 videos had a word wrongly flagged.** The pass mark was 1 in 8.
There were about 1,200 frames, and it took 4 minutes with three videos at a time.

What set it off:

- **Words that are partly hidden or cut off,** such as "lassroom" for "classroom". This
  was the most common cause.
- **Names** of people, places and businesses, and the initials of schools.
- **Misreadings,** and web addresses read as one long word.

One flagged word was a real typo, on an end card, which the owner confirmed.
They had not noticed it before. It does not change the result, as that video had wrong
flags too.

## Why the cards were misleading

They only had clean titles, each fully in view. Real footage is full of signs, shirts,
screens and paper. The test cards were unseen, but they were the same kind of thing as
the practice cards, so they could not show this problem.

The rules could be tuned to these 15 videos, but that would only repeat the mistake. A
better method would first have to tell a title that the student added from words that were
in front of the camera. That is a much harder problem, so this stops here for now.

## Second try: only text that stays still

A title stays in one place for a few seconds. Most scenery moves, because the camera or
the person does. So a word is now only flagged when it also:

- stays in the same place for 3 readings in a row, one second apart,
- has at least 5 letters, as shorter ones are often initials, and
- is close to an everyday word. If the nearest match is a name, it is probably a name.

These rules were worked out on the 15 videos above. There, wrong flags fell from 13
videos to 2, and the real typo was still found. That is not a fair score, because the
rules were made to fit those videos.

**Decided before reading any new videos:** the owner supplied 13 more. To pass, at most
**1 of the 13** may have a word flagged that isn't a typo. Any typos that it misses in
text that stays still will be listed too.

## Result of the second try, run once

| 13 new videos | Needed | Result |
|---|---|---|
| Videos with a wrong flag | 1 at most | **0** |
| Typos found | not set | **0 of 2** |

**It met the pass mark, but the pass mark was not good enough.** A check that never flags
anything would have passed too. The mark should have covered typos found as well, as the
one for the cards did.

Reading through the words afterward turned up two likely typos that it missed:

- The same end card, on screen for only about 2 seconds. The rule needs 3
  readings a second apart.
- A web address with a letter missing, on screen for just over a second. Web addresses
  are skipped by the rules, though a wrong one may be the worst typo to have.

There could be others, as only text that the reader could read was looked through.

Needing 2 readings instead of 3 would have found the first one, with no wrong flags in
these 13 videos, but with wrong flags in 4 of the first 15 instead of 2. That was tried
after seeing the results, so it is an idea for another test and not a result. The new
videos are also from the same series as some of the old ones. A fair test needs videos by
other people, with known typos in some of them.

## Run it again

On Windows, with FFmpeg and the project installed, from this folder:

    python make_cards.py test <empty folder>
    powershell -ExecutionPolicy Bypass -File read_cards.ps1 <the same folder, full path>
    python score.py test <the same folder>
