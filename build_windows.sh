#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
VERSION=$(PYTHONPATH=src python -c "import vortexmedia; print(vortexmedia.__version__)")
export VERSION
mkdir -p build dist
fetch() {
  local file="build/${1##*/}"
  if [[ ! -f "$file" ]]; then
    curl -fsSL "$1" -o "$file.part"
    mv "$file.part" "$file"
  fi
  echo "$2  $file" | sha256sum -c -
}
fetch https://www.python.org/ftp/python/3.12.10/python-3.12.10-embed-amd64.zip 4acbed6dd1c744b0376e3b1cf57ce906f9dc9e95e68824584c8099a63025a3c3
base=https://deb.debian.org/debian/pool/main/n/nsis
fetch "$base/nsis-common_3.11-1_all.deb" 103a3284c1a5356efa0aba90fdfc391c3cde8e7df8726377cef0f98471584047
fetch "$base/nsis_3.11-1_amd64.deb" e6eb6ffb70f0df09e95dedb2d2cf55ad3c2679f7c2ae357d0c00cc4c83178690
for deb in build/nsis{_3.11-1_amd64,-common_3.11-1_all}.deb; do
  dpkg-deb -x "$deb" build/nsis
done
export NSISDIR="$PWD/build/nsis/usr/share/nsis"
export STAGE="$(mktemp -d build/stage.XXXXXXXX)"
unzip -q build/python-3.12.10-embed-amd64.zip -d "$STAGE"
python -m pip install --no-compile --platform win_amd64 --python-version 3.12 --only-binary=:all: --target "$STAGE" --require-hashes -r requirements.lock
bash ci/fpcalc.sh windows "$STAGE"
PYTHONPATH=src python package_windows.py
build/nsis/usr/bin/makensis -V2 "-DSTAGE=$STAGE" "-DVERSION=$VERSION" setup.nsi
sha256sum dist/VortexMedia-Setup-x64.exe
