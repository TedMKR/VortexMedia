#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
[[ $(uname -s) == Darwin ]]
export PYTHONPATH="$PWD/src"
stage=build/macos
mkdir -p "$stage/licenses" "$stage/VortexMedia.iconset" dist/macos
clang -O3 -dynamiclib -arch arm64 -arch x86_64 src/vortexmedia/equalizer.c -o "$stage/vortexeq.dylib"
bash ci/fpcalc.sh macos "$stage"
mv "$stage/Chromaprint-LICENSE.md" "$stage/licenses/"
cp LICENSE "$stage/licenses/"
python - <<'PY'
from importlib.metadata import distribution
from pathlib import Path
import sysconfig

from PySide6.QtWidgets import QApplication
from vortexmedia.branding import APP_ICON
from vortexmedia.design import pix

stage = Path("build/macos")
app = QApplication([])
for size in (16, 32, 128, 256, 512):
    for scale, suffix in ((1, ""), (2, "@2x")):
        path = stage / "VortexMedia.iconset" / f"icon_{size}x{size}{suffix}.png"
        if not pix(APP_ICON, size * scale).save(str(path)):
            raise RuntimeError(path)
licenses = stage / "licenses"
for name in ("PySide6_Essentials", "PySide6_Addons", "shiboken6", "pymediainfo", "pysubs2", "pyinstaller"):
    package = distribution(name)
    for item in package.files:
        if item.name.upper().startswith(("LICENSE", "COPYING", "COPYRIGHT")) and item.suffix != ".py":
            (licenses / f"{name}-{item.name}").write_bytes(package.locate_file(item).read_bytes())
source = Path(sysconfig.get_path("stdlib")) / "LICENSE.txt"
if source.exists():
    (licenses / "Python-LICENSE.txt").write_bytes(source.read_bytes())
PY
iconutil -c icns "$stage/VortexMedia.iconset" -o "$stage/VortexMedia.icns"
python -m PyInstaller --noconfirm --clean macos/VortexMedia.spec
app=dist/VortexMedia.app
codesign --verify --deep --strict --verbose=2 "$app"
ditto -c -k --keepParent "$app" dist/macos/VortexMedia-macOS-universal.zip
python ci/sbom.py macos > dist/macos/macos-python.cdx.json
(cd dist/macos && shasum -a 256 VortexMedia-macOS-universal.zip > SHA256SUMS-macOS)
