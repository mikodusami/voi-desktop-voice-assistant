#!/bin/sh
# Builds Voi's Swift app into macos/build/Voi.app. Needs macOS 26 and Apple's command
# line tools. Downloads nothing.
set -eu
cd "$(dirname "$0")/../macos"
app=build/Voi.app/Contents
mkdir -p "$app/MacOS"
cp Info.plist "$app/Info.plist"
# Built for this Mac's own processor. Written next to the old program and then swapped in,
# because overwriting a program that is running makes macOS kill it.
xcrun swiftc -swift-version 5 -O -target "$(uname -m)-apple-macos26.0" \
    Sources/*.swift -o "$app/MacOS/Voi.new"
mv -f "$app/MacOS/Voi.new" "$app/MacOS/Voi"
# Signed only for this Mac. macOS may ask for the microphone again after a rebuild.
codesign --force --sign - --identifier dev.voi.companion build/Voi.app
"$app/MacOS/Voi" --self-test
