#!/bin/bash
# Checks the finished zip the way a student would use it: unzip it, open it with
# Python and FFmpeg hidden, and make sure it finds problems we put in on purpose.
#
#   bash packaging/check_mac.sh [zip]
#
# Needs an FFmpeg with x264, x265 and SVT-AV1 on this Mac, only to make the test videos. The
# app's window shows for a few seconds, without sound.
set -uo pipefail

zip=${1:-$(ls -t "$HOME"/video-qc-builds/*-mac.zip | head -1)}
# A space and an accent, because real folder names have them.
folder="$(mktemp -d)/video qc café"
mkdir "$folder"
app="$folder/Video QC/Video QC.app"
failed=0
forget=/System/Library/Frameworks/CoreServices.framework/Frameworks/LaunchServices.framework/Support/lsregister
# Otherwise this Mac might try to open assignments with a copy that is gone.
trap '"$forget" -u "$app" 2>/dev/null; rm -rf "$(dirname "$folder")"' EXIT

report() {  # name, then a problem, or nothing if it is fine
    if [ -z "$2" ]; then echo "ok      $1"; else echo "FAILED  $1: $2"; failed=1; fi
}

ditto -x -k "$zip" "$folder" || exit 1

problem=$(codesign --verify --deep --strict "$app" 2>&1)
report "seal" "$problem"

# Anything outside the app and macOS itself would be missing on a student's Mac.
problem=$(find "$app" -type f -exec file {} + | grep -E 'Mach-O' | cut -d: -f1 | sort -u |
    while read -r file; do
        otool -L "$file" | tail -n +2 | awk '{print $1}' |
            grep -v -E '^(@|/usr/lib/|/System/)' | sed "s|^|$(basename "$file") needs |"
    done | sort -u)
report "nothing missing" "$problem"

problem=$(find "$app" -name '*VirtualKeyboard*' | head -1)
report "nothing we can't share" "$problem"

echo '{"format": 1, "name": "Test", "longest": "0:02", "needs_sound": true}' \
    > "$folder/test.videoqc"

make_video() {  # What students and editors export most, and AV1 from screen recorders.
    ffmpeg -nostdin -v error -f lavfi -i 'testsrc2=s=1280x720:r=30:d=4' \
        -f lavfi -i "sine=d=4,volume=0:enable='between(t,2,3.5)'" \
        -vf "drawbox=c=black:t=fill:enable='eq(n,45)',format=yuv420p" \
        -c:v "$2" "$folder/$1" 2> /dev/null || { echo "Could not make $1"; exit 1; }
}
make_video h264.mp4 libx264
make_video hevc.mp4 libx265
make_video prores.mov prores_ks
make_video av1.mp4 libsvtav1

expect() {  # what the app wrote down
    [ -f "$1" ] || { echo "the app closed early, or never opened"; return; }
    for words in '3 things to look at' "The length doesn't match" \
        'Black flash, 0:01' 'No sound, 0:02'; do
        grep -qxF "$words" "$1" || echo "did not show \"$words\""
    done
    # Qt's own player can't show AV1 yet, but the app still has to check it.
    [ "$(basename "$1")" = av1.mp4.txt ] && return
    grep -qE '^Played [1-9][0-9]+ pictures, to 0:04 of 0:04$' "$1" ||
        echo "did not play to the end ($(tail -1 "$1"))"
}

for name in h264.mp4 hevc.mp4 prores.mov av1.mp4; do
    env -i HOME="$HOME" PATH=/usr/bin:/bin "$app/Contents/MacOS/Video QC" \
        --self-check "$folder/$name.txt" "$folder/test.videoqc" "$folder/$name" \
        2> "$folder/$name.log" &
done
wait
for name in h264.mp4 hevc.mp4 prores.mov av1.mp4; do
    report "$name" "$(expect "$folder/$name.txt")"
done

# The way Finder does it, when files are double-clicked or dropped on the icon.
open -n -W -a "$app" "$folder/h264.mp4" "$folder/test.videoqc" \
    --args --self-check "$folder/finder.txt"
report "opened by Finder" "$(expect "$folder/finder.txt")"


# What a teacher does: check a whole folder, then save the report.
class="$folder/Period 3"
mkdir "$class"
ln "$folder/h264.mp4" "$class/Ana.mp4"
echo "This is not a video" > "$class/Ben.mp4"
env -i HOME="$HOME" PATH=/usr/bin:/bin "$app/Contents/MacOS/Video QC" \
    --self-check "$folder/class.txt" "$folder/test.videoqc" "$class" 2> "$folder/class.log"
problem=$(for words in 'Video check: Period 3' 'Ana.mp4' 'Black flash' 'No sound' \
    'Ben.mp4' "Couldn&#x27;t be checked"; do
    grep -qF "$words" "$folder/class.html" 2> /dev/null || echo "report is missing \"$words\""
done)
report "folder and saved report" "$problem"

exit $failed
