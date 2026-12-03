#!/bin/sh
# Sets Voi up on a fresh Mac, the same way every time. Changes nothing outside this folder,
# installs nothing for the whole Mac and reads no keys.
set -eu
cd "$(dirname "$0")/.."
command -v uv >/dev/null || { echo "uv is missing. See https://docs.astral.sh/uv/"; exit 1; }
# Exactly the versions in uv.lock, or an error.
uv sync --locked
# Every Mac has an xcrun, even without the tools behind it. So ask for the Swift compiler.
if [ "$(sw_vers -productVersion | cut -d. -f1)" -ge 26 ] && xcode-select -p >/dev/null 2>&1 \
    && xcrun --find swiftc >/dev/null 2>&1; then
    sh scripts/build_companion.sh
else
    echo "Without macOS 26 and Apple's command line tools, there is no Swift app."
    echo "Voi still works in the terminal: uv run voi start --foreground"
fi
uv run voi doctor || true
echo "Next: store the keys as voi doctor says, then run: uv run voi start"
