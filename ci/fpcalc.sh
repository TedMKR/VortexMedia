#!/usr/bin/env bash
# Official standalone Chromaprint builds include the FFmpeg audio decoder.
set -euo pipefail
case "$1" in
  linux) ext=tar.gz; digest=c968ad4a0821592a79b158fb2e1f46cbe0a22a0a1dbc0743c67d68e75d15d2bb ;;
  windows) ext=zip; digest=b74369726676670af3ab0eadff45f960cf969fdf4a87a971ba37eaf8d530e874 ;;
  *) exit 2 ;;
esac
mkdir -p "$2"
name=chromaprint-fpcalc-1.6.2-$1-x86_64
archive="build/$name.$ext"
mkdir -p build
curl -fsSL --retry 3 "https://github.com/acoustid/chromaprint/releases/download/v1.6.2/$name.$ext" -o "$archive"
echo "$digest  $archive" | sha256sum -c -
if [[ "$1" == linux ]]; then
  tar -xzf "$archive" -C "$2" --strip-components=1 "$name/fpcalc"
else
  unzip -jo "$archive" "$name/fpcalc.exe" -d "$2"
fi
cp docs/Chromaprint-LICENSE.md "$2/"
