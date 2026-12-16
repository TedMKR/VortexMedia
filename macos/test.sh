#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
(cd dist/macos && shasum -a 256 -c SHA256SUMS-macOS)
mkdir -p build
dir=$(mktemp -d "$PWD/build/test.XXXXXXXX")
ditto -x -k dist/macos/VortexMedia-macOS-universal.zip "$dir"
app="$dir/VortexMedia.app"
codesign --verify --deep --strict "$app"
lipo "$app/Contents/MacOS/VortexMedia" -verify_arch x86_64 arm64
lipo "$app/Contents/Frameworks/fpcalc" -verify_arch x86_64 arm64
python -m pip install --require-hashes -r macos/fixture.lock
python - "$app" <<'PY'
from pathlib import Path
import subprocess
import sys
from imageio_ffmpeg import get_ffmpeg_exe

app = Path(sys.argv[1])
clip = app.parent / "Серия 01.mp4"
subprocess.run([get_ffmpeg_exe(), "-loglevel", "error", "-f", "lavfi", "-i",
                "testsrc2=size=320x180:rate=25", "-f", "lavfi", "-i", "sine",
                "-t", "6", "-c:v", "libx264", "-c:a", "aac", clip], check=True)
subprocess.run([app / "Contents/MacOS/VortexMedia", "--smoke-test", clip],
               check=True, timeout=45)
PY
