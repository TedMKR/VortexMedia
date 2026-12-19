#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
[[ $(uname -sm) == "Linux x86_64" ]]
id=io.github.TedMKR.VortexMedia
target=${1:-all}
case "$target" in all|appimage|flatpak) ;; *) echo "Usage: $0 [all|appimage|flatpak]" >&2; exit 2 ;; esac
mkdir -p build dist/linux
stage=$(mktemp -d "$PWD/build/linux.XXXXXXXX")
prefix=$stage/files
mkdir -p "$prefix"/{bin,lib} "$stage/var"
cc -O3 -shared -fPIC src/vortexmedia/equalizer.c -lm -o "$stage/vortexeq.so"
python -m PyInstaller --add-binary "$stage/vortexeq.so:." --noconfirm --name vortexmedia --paths . --paths src \
  --distpath "$prefix/lib" --workpath build/pyi --specpath build \
  --collect-binaries pymediainfo ci/entry.py
install -Dm644 "linux/$id.desktop" "$prefix/share/applications/$id.desktop"
install -Dm644 docs/icon.svg "$prefix/share/icons/hicolor/scalable/apps/$id.svg"
licenses=$prefix/share/licenses/$id
bash ci/fpcalc.sh linux "$prefix/lib/vortexmedia/_internal"
mkdir -p "$licenses"
mv "$prefix/lib/vortexmedia/_internal/Chromaprint-LICENSE.md" "$licenses/"
mkdir -p "$licenses"
cp LICENSE /usr/share/common-licenses/{LGPL-2.1,LGPL-3,GPL-3} "$licenses/"
python - "$licenses" <<'PY'
from importlib.metadata import distribution
from pathlib import Path
import sys
import sysconfig

dest = Path(sys.argv[1])
for name in ('pysubs2', 'pymediainfo', 'jeepney', 'PyInstaller', 'PySide6_Essentials', 'shiboken6'):
    dist = distribution(name)
    for item in dist.files:
        if item.name.upper().startswith(('LICENSE', 'COPYING', 'COPYRIGHT')) and not item.suffix == '.py':
            path = dist.locate_file(item)
            if path.is_file() and path.suffix in ('', '.txt', '.rst', '.md', '.html'):
                (dest / (name + '-' + path.name)).write_bytes(path.read_bytes())
license_file = Path(sysconfig.get_path("stdlib")) / "LICENSE.txt"
if license_file.exists():
    (dest / 'Python-LICENSE.txt').write_bytes(license_file.read_bytes())
PY

if [[ $target != flatpak ]]; then
  appdir=$stage/AppDir
  mkdir "$appdir"
  cp -a "$prefix" "$appdir/usr"
  cp "linux/$id.desktop" "$appdir/"
  cp docs/icon.svg "$appdir/$id.svg"
  ln -s "$id.svg" "$appdir/.DirIcon"
  ln -s ../lib/vortexmedia/vortexmedia "$appdir/usr/bin/vortexmedia"
  cat > "$appdir/AppRun" <<'RUN'
#!/bin/sh
exec "${APPDIR:-$(dirname "$0")}/usr/lib/vortexmedia/vortexmedia" "$@"
RUN
  chmod +x "$appdir/AppRun"
  runtime=$stage/runtime
  curl -fsSL --retry 3 https://github.com/AppImage/type2-runtime/releases/download/20251108/runtime-x86_64 -o "$runtime"
  echo "2fca8b443c92510f1483a883f60061ad09b46b978b2631c807cd873a47ec260d  $runtime" | sha256sum -c -
  image=dist/linux/VortexMedia-x86_64.AppImage
  mksquashfs "$appdir" "$stage/data.squashfs" -noappend -all-root -no-progress -comp gzip
  cat "$runtime" "$stage/data.squashfs" > "$image"
  chmod +x "$image"
fi

if [[ $target != appimage ]]; then
  cat > "$prefix/bin/vortexmedia" <<'RUN'
#!/bin/sh
export QT_QPA_PLATFORMTHEME=xdgdesktopportal
exec /app/lib/vortexmedia/vortexmedia "$@"
RUN
  chmod +x "$prefix/bin/vortexmedia"
  cat > "$stage/metadata" <<META
[Application]
name=$id
runtime=org.freedesktop.Platform/x86_64/25.08
sdk=org.freedesktop.Sdk/x86_64/25.08
META
  flatpak build-finish --command=vortexmedia --share=ipc --socket=wayland \
    --socket=fallback-x11 --socket=pulseaudio --device=dri \
    --filesystem=xdg-videos:ro --filesystem=xdg-download:ro "$stage"
  flatpak build-export "$stage/repo" "$stage" stable
  flatpak build-bundle --runtime-repo=https://dl.flathub.org/repo/flathub.flatpakrepo \
    "$stage/repo" dist/linux/VortexMedia.flatpak "$id" stable
fi
