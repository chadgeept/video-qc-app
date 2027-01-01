# Project decisions

A record of what we decided and why. When a decision changes, add a new entry
rather than deleting the old one.

## 2026-12-26: Purpose

Check finished exports before they go to a client. Camera originals and camera
RAW formats are out of scope for now. (Changed the same day. See "Who it is for".)

## 2026-12-26: Technology

| Job | Choice | Reason |
|---|---|---|
| Language | Python | Readable and beginner-friendly |
| Video and audio analysis | FFmpeg and ffprobe | Mature, handles common delivery formats |
| Interface | PySide6 (Qt) | One codebase for Windows and macOS |
| Tests | pytest | Standard and simple |
| Packaging | PyInstaller | Users will not need to install Python |
| Version control | Git and GitHub | History, undo and backup |

## 2026-12-26: Specs change per video

There is no single fixed delivery spec, so the app works in two ways:

- **Read only:** no expected specs are set. The app shows the actual specs and
  does not judge them.
- **Compare:** expected specs are set before the check. The app shows expected
  against actual and marks each one as met or not met.

Every expected spec is optional. One left blank is shown but not judged.
Saved presets for repeat clients can come later.

## 2026-12-26: Design rules

- Analysis code never depends on the interface.
- Each check is its own module, and all checks report in the same format.
- Video files are never modified.
- Frame rates are stored as exact fractions (23.976 is 24000/1001).
- Black at the start or end is treated differently from black mid-timeline.

## 2026-12-26: How specs are compared

- Resolution, frame rate and audio sample rate can be set. All are optional.
- 23.976 and 24 are different rates, and so are 29.97 and 30.
- A frame rate that may be variable is marked for review, not failed.
- Width and height order matters: 1920x1080 does not match 1080x1920.
- Every audio track must match the sample rate. No audio counts as not met.

## 2026-12-26: How black frames are judged

- Black mid-video is marked for review, even if it is a single frame. That
  includes fades through black, because the app can't tell if they are planned.
- Black at the very start or end is a note and does not affect the result.
- A video that is black all the way through is marked for review.
- A pixel counts as black below 5% brightness, stricter than FFmpeg's default of
  10%, so that dim scenes are less likely to be flagged.
- Timecodes count from 00:00:00:00. 29.97 and 59.94 use drop-frame timecode.
- If FFmpeg has trouble reading the video, the result is review, never pass.

## 2026-12-26: Gaps between clips come first

The most common real problem is two clips that don't quite meet, which leaves a
few frames of black. Frozen frames are rarely an issue, so they move to the end.

- Up to 5 frames of black is reported as a likely gap, and listed first.
- Longer black is reported as a possible fade. Both are marked for review.
- A caption or logo can sit on top of a gap, so a flash also counts when at
  least 80% of the picture is black.
- That looser rule only applies to sudden flashes. If the picture stays at least
  half black for more than 5 frames, it is treated as a dark scene.
- Known limits: a covered gap can be missed inside a dark scene, or when more
  than 20% of the picture is covered. A gap that shows another clip instead of
  black is not detected yet.

## 2026-12-26: Who it is for

High school students and teachers, on Windows PCs and Macs. Chromebooks are not
needed. That means:

- Plain words, with no video jargon where a simple phrase will do.
- Every problem says where it is and how to fix it.
- Very few choices on screen.
- Videos are checked on the computer and never uploaded.
- A clean result says what was checked, and never that a video is perfect.

## 2026-12-26: How the window is built

- The window only shows results. `scan.py` runs the checks, and `checks/` decides
  what counts as a problem.
- All the words people read are in `ui/wording.py`, so they are easy to change.
- Checking happens in the background, so the window never freezes and Cancel
  always works.
- Light colors only for now, so it looks the same everywhere (now dark, see below).

## 2026-12-26: How assignments are shared

A teacher saves the settings as a small file and shares it like a handout.

- **Why a file:** it needs no accounts, server or internet, and nothing about
  students leaves their computer. The cost is that a teacher who changes an
  assignment has to share the file again.
- It is readable text (JSON) with its own ending, `.videoqc`, so the finished app
  can open it with a double-click later.
- A teacher can set length, picture size, frame rate and sound. All are optional.
  Sample rate stays on the command line, because few classes need it.
- **The file is not trusted.** It comes from another computer, so every value is
  checked. A damaged file is refused.
- **A rule the app doesn't know is never skipped.** The file is refused instead,
  because skipping it could tell a student that all is well when it isn't.
- Less than a second over or under the length is allowed. Exports often run a few
  frames long, and "asks for 1:00, yours is 1:00" would make no sense.
- "Sound" means the file has a sound track. The app can't tell yet if it is silent,
  and says so.
- The app forgets the assignment when it closes, so nobody checks against last
  month's by accident. This may be annoying in practice, so ask real students.
- 23.976 and 24 are still different rates. A teacher who picks 24 will fail videos
  made at 23.976, so this is worth watching for in a classroom trial.

## 2026-12-26: Working with AI

This project is built with Claude, an AI coding assistant.

- The owner sets the goals, the audience, the order of work and the working rules.
- For assignment settings, the owner asked for something a teacher sets once and
  shares with a class. Claude proposed the design above and wrote the code and
  tests. The owner still has to try it and accept or change those choices.
- Automated tests and trying the real window are how the work is checked. AI-written
  code is not assumed to be right.
- Commits that Claude helped write say so.

## 2026-12-26: How the trial Windows app is packaged

- PyInstaller puts Python, the window toolkit and FFmpeg in one folder, which is
  shared as a zip.
- **A folder, not a single file:** a single file would unpack about 380 MB every
  time it opens, and is more likely to be mistaken for a virus. The cost is that
  people must unzip it first, so a short "Read me first" file says so.
- The packaged app only ever uses its own FFmpeg, so every student gets the same
  results.
- Builds are kept outside the project and OneDrive, because they are large.
- **Tested by** unzipping the build with Python and FFmpeg hidden from it, then
  checking a video with a known gap. That was on the PC that built it, so it still
  needs a try on a different one.
- **Not ready to share:** the FFmpeg copy used for the first build is licensed
  under the GPL, which has conditions on giving copies to others. An LGPL copy
  should be simpler, and may be smaller. Settle this before anyone else gets it.
- **Not signed:** Windows is likely to warn people the first time. School computers
  may block it.

## 2026-12-26: The FFmpeg copy we share

This replaces the "Not ready to share" note above.

- The trial app now includes an LGPL copy of FFmpeg 9.1. The GPL parts it leaves
  out are for making videos, and this app only reads them.
- It comes from a project that FFmpeg's own download page links to, and its
  fingerprint (SHA-256) was checked after downloading.
- The exact version is fixed, so every build behaves the same and we can point to
  the matching source code.
- The build script refuses a GPL copy or a different version. A rule that a
  script enforces is safer than one we have to remember.
- It also made the zip smaller, from 160 MB to 108 MB.
- The app includes a "Licenses" folder covering FFmpeg, Qt and Python. This is our
  best reading of the licenses, not legal advice.
- `packaging/check_windows.ps1` repeats the student-style check on H.264, H.265 and
  ProRes videos.

## 2026-12-26: Tests run on GitHub

- Every change is tested on Windows and Mac by GitHub Actions, on GitHub's own
  computers. The project is built on a Windows PC, so this is the only regular
  Mac check. It doesn't replace a person trying the app on a Mac.
- The tests make their own small clips, so no real video is ever uploaded.

## 2026-12-26: How silence is judged

The aim is to catch sound that is missing, not moments that are only quiet.

- Below -60 dB counts as silence. Made-up room noise peaking at -57 dB is not
  reported, but real recordings still need to be tried.
- Silence of one second or more mid-video is marked for review. Shorter silence is
  common where lines of speech are cut apart.
- Silence at the start or end is a note, or a review from 5 seconds, because it can
  mean that the music ran out.
- A silent sound track, or none at all, is marked for review. If an assignment
  asks for sound, a missing track is reported only once.
- Some files have no sound data for part of the video, instead of silent data. Both
  count as silence.
- If the sound can't be read, the picture is still checked and the result is review.
- Known limits: only the first sound track is checked, and sound that comes from
  only the left or right side is not noticed yet (added later, see below).
- **Still to measure:** the one second and -60 dB limits are starting points. Test
  them on real student videos, counting missed problems and false alarms.

## 2026-12-26: A miss is worse than a false alarm

Decided by the project owner.

- Missing a real problem defeats the point of the app, so when a check could go
  either way, it should report the problem.
- Too many false alarms make the app annoying and unreliable, so they still count.
  That is why unsure results say "look at this" and never "this is wrong".
- **Where this is heading:** checking films before local student film festivals,
  where a mistake would be seen on a big screen by an audience.
- When the checks are measured on real videos, look at misses first, then false
  alarms.

## 2026-12-26: Which checks come next

Decided by the project owner, from experience with real footage: sound on only one
side is extremely common, and sound that is too loud or too quiet is very common.
Pictures that are too bright, too dark or frozen come up less.

- We rank a check by how often the problem happens, how bad it is if nobody
  notices, and how often it would flag something that is fine.
- Frozen frames stay near the end. Title cards, photos and credits are still on
  purpose, so a simple check would raise many false alarms for a rare problem.

## 2026-12-26: How one-sided sound is judged

- It is reported when one side stays below -45 dB for a second or more while the
  other is clearly heard, above -35 dB.
- The sides are compared, instead of looking for total silence on one, because an
  unused microphone input still hisses. A test showed that exporting to AAC makes
  that hiss about 5 dB louder, so the first limits (-50 and -40) were too tight.
- Pauses in the talking don't split one problem into many.
- Mono sound is fine, because it plays through both speakers. Surround sound is not
  checked.
- **Still to measure:** these limits have only been tried on generated sound.

## 2026-12-26: A dark look

The project owner found the first design dated, and asked for a dark, modern look
that students would think is cool. Claude proposed the colors and layout.

- One bright color, lime, marks the main button and progress. Amber, green and red
  are kept for results, so a color always means something. Words say the same thing,
  for people who can't tell the colors apart.
- Dark only, on every computer, so there is one design to test.
- A test checks that every text color stands out from its background by at least
  4.5 to 1, the usual accessibility minimum.
- Looking at pictures of each page found problems that the tests had missed, such as
  a squashed drop area in a small window. That one now has a test too.
- Problems are listed in time order, so students can work along their timeline.

## 2026-12-26: The review room

The project owner wrote a detailed design brief that put simplicity first. Claude made
three clickable concepts from it. The owner chose the layout of one with the colors of
another, before any app code was written.

- One main button on each screen. Dropping a video starts the check, because nothing
  else needs deciding first.
- Results show the picture, a timeline with a marker for each problem, and a list.
  Picking a problem goes to its place and explains it. The first one is already open.
- "Fix this" is for things that are hardly ever on purpose, such as a black flash.
  "Check this" is for things that could be, such as a silent moment. This only
  changes how findings are shown. The checks and their limits are the same as before.
- Indigo replaces lime. Colors for problems always come with an icon and words.
- "Check a new version" compares with the last check. Edits move everything along the
  timeline, so problems can't be matched by time. One is only called fixed when none
  of its kind are left. This can say too little, but never says too much.
- Results are not saved, because students share school computers. "Open the last
  check" works until the app is closed.
- There is no quality score or time remaining, because we can't work out either one
  honestly.
- Still pictures for now. Playing video needs another Qt package, which would make the
  download larger, so it is a separate step.
- A test found a crash: a late message from an old preview could make the app delete a
  thread that was still running. A test now switches videos quickly to guard against it.

## 2026-12-26: Playing the video, after testing with real files

The project owner tested the review room with real videos. Seven good ones raised no
false alarms. In one with mistakes added on purpose, it missed sound that was far too
loud and far too quiet, which is the next check to build. They also asked for these:

- **Play the video in the app**, to hear a problem without opening another program.
  After picking a problem, it starts two seconds early, because a sound dropping out
  only makes sense if you heard it before.
- **The main button returns to the first page** instead of opening a file window, so
  both ways of starting again work alike. The page says when it wants a new version.
- **Video details are easy to find.** They were already there, but at the end of a
  list and behind a label about the assignment, so they were missed.
- **Sharper icons.** They were pictures, which look blocky when Windows makes
  everything 125% larger. Now they are drawn as shapes.

How it plays:

- Qt's own player is used, which adds 17 MB to the download. Eight formats were tried,
  including H.265, ProRes and 4K, and all of them played.
- The file is only open while it plays. Windows locks open files, and that would stop
  a student from exporting a new version over the old one.

## 2026-12-26: How sound that is too loud or too quiet is judged

The project owner made a video with both mistakes and said when they happen. The eight
other videos in the same folder were measured too, with permission. Only volume numbers
were read. The owner had called seven videos good, so one of the eight is unconfirmed.
Below, "good" means these eight.

- Each moment is compared with the rest of the same video. The loud mistake was hardly
  distorted at all. What made it bad was being about 15 dB louder than usual, so
  looking for distortion alone would have missed it.
- "Usual" is the median, which is the middle reading. The first version used the
  average, and a test showed that a loud mistake raised it enough to hide itself.
- **Much louder:** 12 dB above usual for half a second or more. At 11 dB, a second
  good video was flagged.
- **Much quieter:** 27 dB below usual for a second or more. At 25 dB, a good video was
  flagged for a quiet moment. Fades at either end, or next to silence, don't count.
- **Distorted:** staying within 0.5 dB of the loudest a file can hold for a second. The
  good videos never did this for longer than 0.3 seconds.
- **The whole video is very quiet:** below -33 LUFS. The good ones were -25 to -17.
- All of these say "Check this", because any of them could be on purpose.
- Loudness is measured in LUFS, the broadcast standard, which counts sounds the way
  our ears do.

Known limits:

- One good video is still flagged. It has a loud moment that measures almost the same
  as the deliberate mistake, so no limit could separate them. A person has to judge.
- The limits were chosen using these same videos, so the results on them are
  flattering. New videos are the real test.
- Nobody has tried it on a video that is mostly loud music.

The packaged app check failed at first, because its own test sound was so faint that the
app rightly called the whole video very quiet. The test sound now has a normal volume.

## 2026-12-26: Finding long parts that are too quiet

The first test on unseen videos (see `docs/benchmarks.md`) missed two long quiet parts.
The app also called the normal half of one video too loud. This changes how "usual" and
"too quiet" are worked out.

- **Long quiet parts:** 12 dB below usual for five seconds or more, using sound that has
  been smoothed over three seconds so that gaps between words don't matter. The older
  rule, 27 dB for one second, still finds short drops.
- **"Usual"** now sets the quiet parts aside before taking the middle reading. A plain
  median fails when more than half of the video is too quiet.
- **Fades are left alone.** Four good videos open or close quietly. Three of them fade
  from or into silence, while the mistakes just start or stop. The fourth ends with a
  quiet part just under five seconds long, so only the time limit keeps it from being
  reported.
- Tests written for this found two weak spots before any real video did: exports often
  end with a tiny silent gap that looked like a fade, and a very loud part could still
  raise "usual" in a short video.

Known limits:

- One of the two missed parts is only found up to a limit of about 13 dB, so there is
  little room to spare.
- A quiet mistake that also fades at the start or end of a video is not reported.
- A quiet scene in the middle that is meant to be quiet is reported. It says "Check
  this", so a person decides.
- The limits now rest on all 20 videos, so new ones are needed for a fair score.

## 2026-12-26: Checking a whole folder

For a teacher with a class of videos, or someone running a film festival.

- **One list in name order,** so it can be read next to a class roster. A filter shows
  only the videos that need a look. Sorting by problem would make rows move around
  while someone is reading.
- **The same results screen** opens for each video, so there is nothing new to learn.
- **One video at a time.** FFmpeg already uses several processor cores for each video,
  and school computers are often old.
- **One bad file never stops the rest.** It is listed with the reason. Stopping early
  keeps the results so far.
- **Folders inside the folder count,** because class downloads often have one for each
  student.
- **Nothing is saved yet.** The list has students' names in it, so a saved report should
  be something a teacher chooses to make. That is the next step if teachers want it.

All the tests passed while the list was drawn wrong: a very long file name pushed every
row sideways and cut off the icons. Looking at a screenshot found it, and a test now
covers it.

## 2026-12-26: The packaged app check runs on a hidden desktop

The check opens the real app three times. Its windows kept jumping in front of the
owner's work, so they closed them, and the check failed. That looked like a crash until
the owner explained it. The windows now open on a separate Windows desktop that is never
shown. If that desktop can't be made, the check stops with an error.

## 2026-12-26: Short pauses are not a problem

A good video was flagged for a pause of 1.4 seconds. A big drop in loudness (27 dB) now
has to last 1.5 seconds instead of 1 before it is reported.

Limits from 0.8 to 2.5 seconds were tried on all 26 videos. Everything from 1.2 to 1.8
cleared the false alarm and still found every known mistake, so 1.5 is in the middle. The
shortest real mistake lasts 2.1 seconds. The cost is that a dropout of 1 to 1.5 seconds
is no longer reported, unless it is completely silent, which the silence check finds.

## 2026-12-26: First try on another PC, and a new icon

The project owner ran the trial app on a second Windows PC. It opened quickly, the good
video passed, the one with mistakes showed the right problems, and playback worked. They
didn't remember a Windows warning, so whether one appears is still open. Checking a
folder there still has to be tried.

- **A tip was confusing.** "Then listen for hiss" sounded like hiss was the goal. It now
  says to match the rest, and that background noise gets louder too.
- **The icon was blurry** because its file held only one large size, which Windows shrank.
  It now holds eleven, including the ones for screens set to 125% and 150%.
- **The new icon** is a play button with a check mark. Three ideas were compared at real
  taskbar sizes. This one was the clearest when tiny, on both dark and light.

## 2026-12-26: Saved reports

A teacher can save the list from a folder check, with what to fix in each video.

- **Only when someone asks.** The report has students' names in it, and school computers
  are shared. The app still saves nothing by itself.
- **A web page, not a PDF or a spreadsheet.** It opens on any computer without another
  program, and a browser can print it or turn it into a PDF.
- **Nothing to load.** The page is one file with no scripts, pictures or links, so opening
  it never contacts anyone.
- **File names are escaped.** They come from students, and a Mac allows a name that a
  browser would run as code. A test covers this, and fails without the escaping.
- **The same words and order as the app,** from the same code, so the two can't disagree.

Printing a made-up class to PDF showed a big gap on the first page, which was then fixed.

## 2026-12-26: Trying a spelling check before building one

The project owner put a misspelled title in a test video, and the app can't find those.
Before adding a feature, an experiment asked whether it could work on the student's own
computer. The pass mark was saved in Git before any results: find 16 of 24 typos, and
wrongly flag at most 1 of 36 correct cards.

It found 18 of 24 and wrongly flagged none, using the text reader and dictionary that
come with Windows. But the cards were made up, so it was then tried on 15 real videos,
with the owner's permission and a new pass mark: wrong flags in at most 1 video in 8.

**It failed, with wrong flags in 13 of 15, so it was not built.** Names, and words partly
hidden on signs and shirts, set it off. Warnings that are usually wrong would teach
students to ignore the ones that are right. The details are in
[the experiment](../experiments/on_screen_spelling/README.md).

A second try only checked text that stays still, on 13 new videos. It had no wrong flags,
but missed both typos that were found by reading the results. The pass mark had only
covered wrong flags, which was a mistake: a check that finds nothing would pass it. It
stays out of the app until it can be tested on other people's videos with known typos.

## 2026-12-27: Working on a PC and a Mac

- The app is for Windows and Mac, so it is now developed on both.
- The two computers share work only through GitHub, one branch per task. Copying the
  folder between them, or syncing it, could mix up unfinished changes.
- First run on a real Mac: the tests passed, and the window opened and showed the
  right results for a practice video with a black flash and missing sound. Playing
  video with sound was not tried by a person.
- This was set up by Claude. It ran the app on the Mac instead of assuming it would work.

## 2026-12-27: Finding a picture that freezes

This was left near the end because titles and photos are still on purpose. The project
owner agreed to try it, and the pass mark was set before testing, as with spelling.

- **Only a moving shot that stops and moves again is reported.** A still part that begins
  with a cut or a fade is left alone, because that is how photos and titles usually start.
  A cut can be missed after a very shaky shot, where every frame changes a lot.
- It is always "Check this", never "Fix this", because a freeze can be an effect.
- The first idea, comparing pictures from before and after, found 5 of 20. It was dropped.
- It passed, but only just on wrong warnings. If it bothers people with real student
  videos, take it out or make it stricter. The details are in
  [the experiment](../experiments/frozen_picture/README.md).
- The movement is measured while looking for black, so the video is still read once. That
  adds about half a second for each minute of 1080p video on the Mac mini.
- A tiny picture of every frame is kept while scanning, to recognize fades, and deleted
  afterwards. The first version read parts of the video again instead. A second review by
  Claude found that this could lose the whole result for a damaged video, and look at the
  wrong frames in some phone videos.
- Claude suggested the rules, wrote the code and ran the test overnight. The owner has
  still to try it on real videos.

**Later that day, on 14 of the owner's finished videos:** 18 warnings in 5 videos. The
owner said 15 of them were wrong. They were animated graphics that pause on purpose, which
the two test films don't have.

- **Now a stop is left alone if the movement slows down smoothly first**, as animated
  graphics do. A mistake usually stops suddenly.
- The pass mark covered misses as well this time, after the spelling check showed that
  counting only wrong warnings is not enough. Of 33 planted freezes that the old rules
  found, the new ones found 31.
- **It still failed on wrong warnings.** It gave 3 on 27 other finished videos, where 1
  was allowed, and the owner said all 3 were planned. Across all 41 videos, none of its
  warnings was a real freeze.
- **So the check was taken out, and the owner agreed.** Planned pauses are common, real
  freezes never turned up, and people stop reading warnings that are usually wrong. The
  experiment stays.
- The first test passed because two films without animated graphics are not like the
  videos this app is for. Next time, a check has to pass on the owner's finished videos
  before it goes in.

## 2026-12-27: More checks, after testing the ideas first

The owner asked for severity levels, dismissing, black bars, loudness, peaks and channel
checks, and for each idea to be tested before it was built. "I'd rather exclude an
unreliable feature than include one that frequently produces false positives."

**A problem found on the way.** The sound checks gave 63 warnings on two professional
films, because films have bigger swings between quiet and loud than the short videos that
the limits came from. From three of a kind, they now share one card that lists every time.
The limits have not changed. That needs more real videos.

- **Severity:** the three levels stay "Fix this", "Check this" and "Good to know", because
  "critical error" sounds alarming for what may be a choice. The list now has a heading for
  each, and saved reports include the notes.
- **Dismissing:** a dismissed problem moves to the end of the list, stops counting and can
  be put back. Reports list what was dismissed, so nothing is hidden from a teacher. What an
  assignment asks for can't be dismissed. It lasts until the app closes, because school
  computers are shared, and it isn't carried over to a new version, because edits move
  everything along the timeline.
- **Black bars:** uneven bars, or black on all four sides, say "Check this". Matching bars
  are a common choice, so they are only a note. The whole video is judged at once, so one
  clip of the wrong shape is not noticed. FFmpeg's own detector is only in its GPL version,
  which we decided not to share, so the app has its own.
- **Loudness and peaks:** always shown, and only judged if an assignment asks. The two films
  measure -12 and -17 LUFS and both peak above 0 dB, so any fixed rule would flag good work.
  Mono is measured as it sounds from two speakers.
- **Clipping:** not built. Saving sound as AAC wipes out the evidence, and the old "may be
  distorted" warning came up as often for loud, carefully limited sound as for clipped
  sound. It now says "As loud as it can go", which is all it really knows.
- **Lopsided sound:** built, after finding 20 of 20 planted mistakes with no wrong warnings.
- **Sound that cancels itself out:** not built. It found 13 of 20, and needed 16. See
  [the experiment](../experiments/stereo_problems/README.md).

Looking at pictures of the new pages found three faults that every test had missed. One
warning in those pictures was first blamed on black bars, and "fixed". Checking showed
that the real cause was a very rough export, so that change was taken out again.

Claude tested the ideas, wrote the code and chose the limits. The owner has still to try it
on real videos.

## 2026-12-27: Smoother playback

The owner checked four videos at once on Windows. The checks worked, but playing a video
was very laggy.

- **The cause:** the app turned every full-size frame into a picture, then shrank it to
  fit. On the Mac mini that took about 10 ms for a 4K frame, and at 60 frames a second
  there are only 16 ms for everything.
- **The fix:** while a video plays, Qt sends its frames straight to the graphics card. The
  app only makes a picture of the last frame, for when it is paused.
- With a 4K video at 60 frames a second, the longest time the window froze went from 563
  to 42 ms. That was one run each, on the Mac mini.
- On Windows, checking now gives way to other programs, so that a video can play while
  the rest of a folder is checked. The gain from this has not been measured.
- The picture has square corners while it plays, because the graphics card draws it.

The owner tried it on Windows. Playing was better, but clicking the timeline was still
slow, and then the video was uneven until it caught up.

- **The cause:** most videos can only be read from certain frames, which can be many
  seconds apart. The sound and the clock started before the right frame was ready, so the
  video then played at up to double speed to catch up.
- **The fix:** everything holds still until that frame arrives. Meanwhile, the app shows a
  still of the new place, which it can fetch much sooner.
- With a 4K video that has few such frames, the new place shows after about 0.2 seconds
  instead of 0.6 to 1.3, on the Mac mini. The video still needs as long to carry on.

Skipping around still looked jumpy to the owner on Windows. Two things were changed, but
this was not seen on the Mac, so they may not be the whole cause.

- **One screen for everything while playing.** The still used to be on a different part of
  the window, and swapping the two can flash. Now the still goes on the video's screen.
- **Picking a problem while playing** showed the problem, then went back two seconds. Now
  it goes straight to two seconds before it.

That looked smoother to the owner, but now the sound was glitchy after a jump, and seemed
to fade in. Only the player's own sound was recorded, on the owner's PC, while a script
jumped around a steady tone and three real videos.

- **The glitch:** in 23 of 36 starts, the sound came back, cut out for 10 or 20
  milliseconds, then came back again. This was always over within 0.12 seconds. Now the
  sound stays off for that moment, then comes in over 0.04 seconds. In the same 36 starts,
  no sound cut out after coming back. The price is that sound returns about 0.15 seconds
  later than before. Jumps take as long as they did.
- **The fade was not in the recordings**, so something after the app adds it. The likely
  cause is speakers that doze off when a jump closes the sound connection. The app now
  sends silence as well while a video plays, to keep the connection open. Only listening
  can tell whether that helped.

## 2026-12-27: A short fade is not a black flash

The app said "Fix this" about two planned fades through black in the owner's finished
videos. It only looked at how long the black lasted. This changes what was decided on
2026-12-26, when all black in the middle of a video was marked for review.

- **Short black is only a note if the picture fades smoothly on both sides.** A cut on
  either side is still a black flash, because a clip can fade out and still have a gap
  after it.
- Longer black is still "Check this", even with fades. That is a gentler warning.
- **Why this check was fixed and the freeze check was taken out:** this one has found real
  mistakes, and how the brightness changes tells the two apart clearly.
- A missed flash is worse than a wrong warning, so most of the test was about misses. All
  60 planted gaps were still found. See [the experiment](../experiments/black_fades/README.md).
- The owner said which warnings were wrong. Claude measured why, suggested the rule and the
  pass marks, and ran the test.

## 2026-12-27: Loud music still gets a warning

The app gave 8 warnings of "As loud as it can go" for music that the owner said is loud but
clean. A limit closer to the top was tested and **not used**. It needed to find 18 of 20 clips
that were distorted for 3 seconds, and found 17.

- The pass mark was not moved, although it was close. A mark that moves after the result
  proves nothing.
- The warning stays as it is, because a miss is worse. It says "Check this", shares one card
  when it comes up often, and says that loud music can be fine.
- See [the experiment](../experiments/loud_music/README.md).

## 2026-12-27: How the trial Mac app is packaged

It follows the Windows app: PyInstaller, a zip, and its own FFmpeg.

- **We build FFmpeg ourselves.** Homebrew's copy is GPL, which we decided not to share,
  and needs dozens of other files. Ours is LGPL and only needs what every Mac has. The
  script refuses any source code but the one that was checked, by its fingerprint.
- **The build works out which macOS it needs,** by asking every program inside. That
  caught two problems that could have stopped the app from opening on older Macs. Homebrew's Python
  only runs on the macOS it was made for, which was 27. And Qt for Python 6.12 says it
  runs on macOS 14, but parts of it need 26.
- **So the app is built with the Python from python.org and Qt 6.11.3.** It needs macOS
  15, which every Mac with an Apple chip can have. The script unpacks that Python into a
  folder of its own, so building needs no password and changes nothing else on the Mac.
- **Double-clicked files work differently.** Windows starts the app with their names,
  but a Mac sends a message to the app that is already open. The app now listens for it.
- **The app can check itself,** with `--self-check`. A script can't read another app's
  window on a Mac without a special permission, so the app writes down what it shows.
- **Tested by** unzipping it with Python and FFmpeg hidden, then checking four kinds of
  video with known problems, playing all but AV1, and opening one the way Finder does. The
  check was also run on a copy with a part removed, to be sure that it can fail. That
  was all on the Mac that built it, so it still needs a try on a different one.
- **AV1 video needed another library,** dav1d, which the Windows copy of FFmpeg already
  has. Without it, the app wrongly said that the file may be damaged. Editors rarely
  export AV1, but some screen recorders do. The app now finds
  the problems in them, but **can't play them:** Qt 6.11's own player shows no picture.
  Qt 6.12 did, on an M4, so look at this again when a version of it runs on older Macs.
- **Not signed:** a Mac will warn people the first time, and they have to allow it in
  System Settings. Avoiding that needs a paid Apple developer account.
- **Apple chips only.** An Intel Mac would need its own build.
- Claude wrote this and ran the checks. The owner approved the downloads, and has still
  to open the app.

## 2026-12-27: Crowded timeline markers share one

A film with 29 sound warnings had markers drawn on top of each other. Claude found it by
looking at a picture of the page, and the owner asked for it to be tidied.

- **Markers that are too close share one, with a number.** It shows the most serious level
  among them, so a "Fix this" can't hide behind a "Check this".
- Clicking it goes to the most serious place first, and clicking again goes to the next.
  Resting the mouse on it names the places.
- Nothing is left out. The list beside the video still shows every time.

## 2026-12-27: Short one-sided sound, found by an outside review

Another AI model, Claude Fable, was asked to review the whole project without being told
what to expect. It found that 6 or 8 seconds of sound on one side passed as "No problems found"
when the other side had a faint hiss. All 312 tests passed at the time, because nobody had
thought of that case.

- **Its claim was checked first,** by making new clips and running the app on them.
- **A side now also counts as missing if it is below -40 dB and at least 15 dB below the other
  side** for 2 whole seconds. Before, it had to be nearly silent.
- **One pass mark was missed.** It allowed no warnings in a film, and the older part of the
  check gives one there. The new rule adds none, so Claude suggested using it anyway and
  left the choice to the owner. Next time, the mark should compare before and after.
- **Surround sound gets a note** that its sides weren't compared. Silence would look like a pass.
  It also stops one-sided sound from being called fixed when the new version is in surround.
- See [the experiment](../experiments/short_one_sided/README.md).

## 2026-12-27: Getting ready to share

- **Cancel now works even when a video stops responding,** such as on a network drive that has
  gone quiet. Before, the app only asked whether to stop when FFmpeg reported progress, so
  Cancel and closing the window could wait for as long as FFmpeg did. The review suspected
  this, and a stand-in for FFmpeg that says nothing proved it. A watching thread now asks ten
  times a second.
- **The README starts with what a teacher needs,** then how well the app works, then how to
  build it. It used to promise a check for clipping that was never built.
- **It says who did what,** and that the app has no AI inside. Someone who reads the project
  should not have to work that out.

### What the last two reviews found

Claude worked with two fresh AI reviewers that hadn't seen the reasons behind the code. One
acted as a newcomer and one hunted for bugs. Each claim was checked before anything changed,
and each fault got a test that failed first. Fixed:

- An assignment that couldn't be read was dropped, and a video dropped with it was still
  checked. The clean result could look like a match. Now the check doesn't start.
- "Fixed" was sometimes said about a problem that the new check never looked for.
- Checking one video after a folder made the folder's list impossible to open again.
- Help was squashed on a small screen, a video with one black frame gave an error, and the end
  of the timeline showed black.
- The list could say 0:11 for a problem at 00:00:12:00, because one was rounded and the other
  cut off. Sound problems now start on a frame.

### Sound times could drift, and no review noticed

- **The fault:** the app took it for granted that FFmpeg gives 48,000 samples a second. Many
  videos have 44,100, so each "second" was too long. One-sided, lopsided and distorted sound
  was reported too early, by about 25 seconds after five minutes.
- **How it was found:** while making the README picture. The sound was muted at 0:34, and the
  app said 0:32.
- **Why tests missed it:** the clips were short, or had 48,000. The first test of the fix
  uses three rates.
- **What it changed:** none of the warnings on 42 real videos, although 17 of 40 looked at
  use 44,100. Any longer video with one side missing could have been affected.
- **The lesson:** a test can share a wrong idea with the code. Compare the answer with
  something known from outside, such as a mistake put in at an exact time.

## 2026-12-27: The code has the MIT license

- **Why have one:** without a license, people can read public code but have no clear
  permission to use it.
- **Why MIT:** it is short and well known. Anyone can use the code if they keep the notice,
  and nobody can hold the author responsible if it goes wrong.
- **What it doesn't cover:** FFmpeg, Qt, Python and the film in the pictures keep their own
  licenses. The Windows app's "Licenses" folder covers everything inside the app.

## 2026-12-28: A classroom trial comes before more features

- **Why:** the tests show that the app finds mistakes. They can't show whether a student
  understands it, and no student or teacher has tried it.
- **How:** five students and a teacher, a film with three known mistakes, and no help. The
  pass marks are written first, the same way as for the checks.
- See [the plan](classroom_trial.md). It hasn't been run yet.

## 2026-12-30: Getting ready for other people

The owner wants to give the app to teachers and students, and let other people read the
project. Claude went through it as each of them would.

- **The Windows instructions stopped at the warning.** They said that Windows may protect the PC,
  but not that "Run anyway" is hidden behind "More info". Now they do, and there is a one-page
  [quick start](quick_start.md).
- **Still to do: open the finished apps on computers that have never had the project.** The Mac
  app has only run on the Mac that built it. An early Windows version ran on a second PC. Neither
  has been tried on a locked-down school computer.
- **The check covers a teacher's job too:** a folder with a good file and a broken one, then a
  saved report.
- **The README claimed too much.** It said that every check had a pass mark set first. The
  loudness and black bar limits didn't. The fairest test now comes first, with both of its
  scores: 5 of 8 against the notes, and 6 of 9 after the owner agreed with one more warning.
- **An independent review by another AI agent caught two mistakes in this work.** The README gave
  only the higher score as if it were the first one, and its main picture still showed the old
  sound timing fault. Both were checked, then fixed.

## 2026-12-30: A public copy, and what goes with it

- **This project was started again from the finished files,** without the earlier history, so that
  private details stay private. The dates in this file show when each decision was made.
- **Qt's Virtual Keyboard came along by accident.** The packaging tool adds it, the app never uses
  it, and it is only free under the GPL. The rest of Qt that we use is LGPL. Both builds now take it out,
  with the other parts it needed, and the checks fail if it comes back.
- Python's license now goes inside the apps, instead of only a link to it.
- The source code of FFmpeg goes on the same page as the downloads, because a link to someone
  else's website could stop working. This is our best reading of the licenses, not legal advice.

## 2026-12-31: The second fair test failed, and we publish it

- **The owner asked why spelling counted against the app,** when it never claimed to check it. They were
  right, so tests now score only what the app says it does, and mention the rest.
- **A script hid the mistakes** in the owner's choice of videos, so nobody could know the answers.
- **It missed all three marks.** The marks stay where they were set. See
  [the experiment](../experiments/fair_test/README.md).
- **Next:** find out why quiet parts are missed, then test the fix on videos that are new again.
- Claude wrote the script and the rules. The owner chose the videos and judged 46 moments.

## 2026-12-31: The fix for quiet parts missed its mark by one

- **Two causes:** averaging hid parts shorter than about 8 seconds, and each part was compared with the whole
  video instead of with what is next to it. The new rule looks for a sudden drop and a jump back.
- **On new videos it found 17 of 24,** and needed 18. Version 0.1.0 finds 12 of the same 24.
- **The mark was not moved,** although it was close. The write-up says that it failed.
- **Whether to release it is a separate question,** and the owner decides. A missed mark means that the check
  isn't good enough yet. It doesn't mean that the old version is better.
- See [the experiment](../experiments/quiet_parts/README.md). Claude found the causes and wrote the rule. The
  owner supplied the videos and ran the test.

## 2026-12-31: Version 0.2.0 has the fix, although it missed its mark

- **The owner asked for a version with the fix,** and approves it before it is released. It finds 17 where
  0.1.0 finds 12, loses nothing, and added a warning that matched nothing in 2 of 22 unchanged videos.
  The README says that it missed its mark.
- **The downloads now have the same name every time.** With the version in the name, a link to the newest one
  would break with each release.

## 2026-12-31: A review before releasing 0.2.0, and what it changed

The owner asked a different AI model (Claude Fable, in a new chat that had not seen this work) to review
everything before release, with a brief that said to take nothing on trust. It read the code, ran all the
tests twice (once with the FFmpeg copy that ships in the app), re-added the numbers in the README from the
raw results, and tried the quiet-part rule on made-up readings. It then made the fixes below, test first.

- **The Windows zip had OpenSSL in it, from this PC.** The packaging tool found Qt's plug-in for secure
  connections and copied a 2022 copy of OpenSSL that another program had left in the Windows system folder.
  The app never goes online. The build now leaves OpenSSL out, the check fails if any is inside, and the
  check was run on the old zip to prove that it catches it. **Lesson:** look at what is inside a download,
  not only at whether it works.
- **A passing check could be for the wrong zip.** The check picked the newest zip in a folder without
  saying which. It now names the zip, its fingerprint and its version first.
- **"Tests run on GitHub" (2026-12-26, above) was not true for the public copy.** The file that tells
  GitHub to run them was missing there. It is back, so the claim holds again.
- **A class list could be lost.** Checking an empty folder wiped the last list, and closing the window or
  checking another folder dropped a list without a word. Now the old list stays until there are new videos,
  and the app asks once before a list that isn't saved is lost. **The cost:** one more question for someone
  who never wanted a report. The classroom trial should show whether it is asked too often.
- **A folder check skipped some kinds of video** (.mpg, .m2ts and others). A video that is left out looks
  the same as one with no problems, so the list of endings is now long.
- **The window could stay on "Checking" forever** if showing the results failed. One real cause was a video
  with less than one frame a second. Both are fixed, and each has a test.
- **The app now says which version it is,** in Help, in a saved report and in the download's "Read me first".
  The number is written in one place.
- **The build accepts only the FFmpeg, Qt and Python that the license notes name.** For FFmpeg it compares a
  fingerprint of the files, taken from the copy that 0.1.0 and 0.2.0 were tested with on this PC.
- **The README named two of the three pass marks** of the fair test. It names all three now, and says that
  some of the 35 videos are versions of the same film.

**Not changed:** the limits of the quiet-part rule. The review found gaps (two quiet parts three seconds
apart are both missed, and so is a 16 dB drop that fades in and out over a second and a half), but only on
made-up readings. Changing a limit needs a new test on videos that the rule has never seen, with the pass
mark set first.

**Could not be checked from the PC:** anything on a Mac, and how the packaged app looks on a real screen.

**How AI was used:** Claude Fable reviewed and wrote the fixes while the owner was away, without pushing
or publishing anything. The owner decides what is released.

## 2027-01-01: A picture that ends before the sound

An audit by Claude found that 8 seconds of picture under 20 seconds of sound passed, and even matched an
assignment that asked for 0:20. Telling a teacher that something matches when it doesn't is the worst
mistake this app can make.

- **It is reported from one second.** The two never end at exactly the same moment, because sound is saved
  in blocks that don't line up with the frames. In 20 finished videos (two open films, one download and 17
  that come with macOS), the sound ran on for up to 0.03 seconds. In 12 test exports, the most was 0.12. One
  second is well clear of both, is what an assignment's length already allows, and is the least that times
  like "0:08" can show.
- **It says "Fix this",** because it is hardly ever on purpose.
- **The length of such a video is never a match.** It has two lengths, so the app shows both. If neither
  fits, the length doesn't match. If one does, the length "could not be confirmed".
- **The last frame can stay for a while.** Screen recordings only add a frame when something moves. MP4 and
  MOV files store how long the last frame stays, and the app goes by that. Other files don't, so there it
  could be as long as the longest frame before it.
- **Sound that ends first was already reported,** as silence at the end. Silence that comes only from
  the picture ending early isn't listed as a second problem.

- **Sound that stops up to 0.05 seconds short of a whole second is shown as that second.** The Windows test
  with FFmpeg 7.1.1 found that 8 seconds of sound could seem to end at 7.98, which was shown as 0:07.
  This is done once, where the times are made, so the message, the length and the list always agree.
  Times everywhere else are still cut off and not rounded, or a problem could be shown later than it starts.

**Known limits:** only the first sound track is compared, like the other sound checks. An MP4 whose last frame
is stored as lasting for many seconds isn't reported, because it looks the same as a screen recording. The
20 videos aren't student work, and some are versions of the same clip, so watch for wrong warnings in the
classroom trial.

## 2027-01-01: Saying how many files a folder check skipped

- **Why:** a video with an unusual ending, such as .m2t or none at all, was skipped without a word. That looks
  the same as a video with no problems.
- **Only a number, on one line.** Files that are known not to be videos, such as documents, photos, music,
  editing projects and hidden files, aren't counted, or the line would show for almost every class.
- Any file can still be tried by dropping it on the window by itself.

Claude found both problems, chose the limit and the words, and wrote the code and tests. The owner decides
whether they are released.

## Roadmap

1. Spec reading and comparison (done)
2. Black frames and gaps between clips (done)
3. Basic window with drag and drop (done)
4. Assignment settings that a teacher can set once and share (done)
5. Trial Windows app that needs no setup (done, and tried on a second PC)
6. Unexpected silence (done)
7. Sound on only one side (done)
8. Dark, more modern look (done)
9. Review room, with a timeline and a check for what was fixed (done)
10. Sound that is too loud and distorted, or too quiet (done)
11. Playing the video inside the app (done)
12. Checking a whole folder (done). The list can be saved as a report (done)
13. A picture that freezes (built, then taken out after it failed on real videos)
14. Stray frames from another clip, pictures too bright or dark
15. Finished Windows and macOS apps

Tried and not built: spelling in on-screen text, which had too many wrong flags at first,
and then missed real typos.

## Milestone 1 is done when

- It shows resolution, frame rate, duration, video codec and audio details.
- It compares resolution and frame rate when expected values are given.
- Missing, corrupt and audio-only files give a helpful message.
- Automated tests pass using small generated clips, not client footage.
- The README explains how to run it.
- The work is saved in Git as small, clearly described commits.
