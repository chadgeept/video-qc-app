#!/bin/bash
# Gets this Mac ready to build the Mac app. You only need to do it once.
#
#   bash packaging/prepare_mac.sh <folder with the three downloads>
#
# It needs Apple's Command Line Tools and these files:
#   https://www.python.org/ftp/python/3.13.17/python-3.13.17-macos11.pkg
#   https://ffmpeg.org/releases/ffmpeg-9.1.tar.xz
#   https://downloads.videolan.org/pub/videolan/dav1d/1.6.0/dav1d-1.6.0.tar.xz
#
# It makes two things in video-qc-builds, and changes nothing else on this Mac:
#   python-mac      Python from python.org. Homebrew's only runs on the macOS it was
#                   made for, so an app made with it wouldn't open on an older Mac.
#   ffmpeg-9.1-mac  FFmpeg, with dav1d to read AV1 video. Homebrew's can't be shared
#                   the same way, because it is GPL and needs dozens of other files.
#                   This one is LGPL, and only needs what comes with every Mac.
set -euo pipefail

# These versions are also named in mac/About.txt, and two of them in build_mac.py.
PYTHON=python-3.13.17-macos11.pkg
FFMPEG=ffmpeg-9.1.tar.xz
DAV1D=dav1d-1.6.0.tar.xz
# Qt for Python 6.12 only runs on macOS 26, although it says 14. This one needs 15,
# which every Mac with an Apple chip can have.
QT=6.11.3

downloads=$(cd "${1:?"Say which folder the downloads are in"}" && pwd)
project=$(cd "$(dirname "$0")/.." && pwd)
out="$HOME/video-qc-builds"
export MACOSX_DEPLOYMENT_TARGET=13.0  # older than Qt needs, so never the limit

# Only accept the same files that were checked when this was written.
(cd "$downloads" && shasum -a 256 --check --quiet) <<END
3053592af66128269efab37fe7851a4894920b27c442aeec99ce4d34d17c07e3  $PYTHON
1a4d394ae63d190a526cd052eb4415c156b5c5e2df37efab41a7de0b8fde2433  $FFMPEG
bf6e056c1260cd0de03bacc41a49c738809750c7c3544ec2629070dc512562b7  $DAV1D
END

work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
mkdir -p "$out"

echo "Unpacking Python"
# Unpacked instead of installed, so it needs no password. Its files expect to be in
# /Library/Frameworks, so point them at each other instead, and then seal them again.
framework="$out/python-mac/Python.framework"
usual=/Library/Frameworks/Python.framework/Versions/3.13/
rm -rf "$out/python-mac"
mkdir -p "$out/python-mac"
pkgutil --expand-full "$downloads/$PYTHON" "$work/python"
mv "$work/python/Python_Framework.pkg/Payload" "$framework"
cd "$framework/Versions/3.13"
find . -type f \( -perm +111 -o -name '*.so' -o -name '*.dylib' \) |
    while read -r file; do
        links=$(otool -L "$file" 2> /dev/null | awk '{print $1}' |
            grep "^$usual" | sort -u) || continue
        folders=$(dirname "${file#./}")
        up=$([ "$folders" = . ] || sed -E 's|[^/]+|..|g; s|$|/|' <<< "$folders")
        changes=()
        for link in $links; do
            changes+=(-change "$link" "@loader_path/$up${link#"$usual"}")
        done
        # It warns that this breaks the seal, which is mended straight after.
        install_name_tool "${changes[@]}" "$file" 2>&1 |
            grep -v "will invalidate the code signature" || true
        codesign --force --sign - "$file" 2>&1 | grep -v "replacing existing" || true
    done
cd "$project"
"$framework/Versions/3.13/bin/python3.13" -m venv "$out/python-mac/venv"
tools="$out/python-mac/venv/bin"
"$tools/python" -m pip install --quiet --disable-pip-version-check \
    -e "$project[package,dev]" \
    PySide6-Essentials==$QT PySide6-Addons==$QT meson ninja pkgconf
export PATH="$tools:$PATH"

echo "Building dav1d"
tar -xf "$downloads/$DAV1D" -C "$work"
meson setup "$work/dav1d-made" "$work/${DAV1D%.tar.xz}" --prefix "$work/dav1d" \
    --libdir lib --buildtype release --default-library static \
    -Denable_tools=false -Denable_tests=false > "$work/log" 2>&1 &&
    meson install -C "$work/dav1d-made" >> "$work/log" 2>&1 ||
    { tail -20 "$work/log"; exit 1; }

echo "Building FFmpeg"
tar -xf "$downloads/$FFMPEG" -C "$work"
cd "$work/${FFMPEG%.tar.xz}"
# "disable-autodetect" stops it from using whatever happens to be on this Mac.
# The app never goes online, so its FFmpeg can't either.
{ PKG_CONFIG_LIBDIR="$work/dav1d/lib/pkgconfig" ./configure --cc=clang --arch=arm64 \
    --disable-autodetect --enable-zlib --enable-libdav1d --disable-network \
    --disable-avdevice --disable-ffplay --disable-doc --disable-debug &&
    make -j"$(sysctl -n hw.ncpu)" ffmpeg ffprobe; } > "$work/log" 2>&1 ||
    { tail -20 "$work/log"; exit 1; }
mkdir -p "$out/ffmpeg-9.1-mac"
cp ffmpeg ffprobe "$out/ffmpeg-9.1-mac"
echo "Ready. Now run: $tools/python packaging/build_mac.py"
