#!/usr/bin/env bash
# Run in a disposable Ubuntu runner with Xvfb and a private session bus.
set -euo pipefail
cd dist/linux
sha256sum -c SHA256SUMS
app=io.github.TedMKR.VortexMedia
clip="$PWD/Видео test.mp4"
ffmpeg -loglevel error -f lavfi -i testsrc2=size=640x360:rate=24 -f lavfi -i sine \
  -t 5 -c:v libx264 -c:a aac "$clip"
trap 'rm -f "$clip"' EXIT
export XDG_RUNTIME_DIR="$(mktemp -d)"
export QT_XCB_GL_INTEGRATION=none
image=./VortexMedia-x86_64.AppImage
timeout 45 "$image" --appimage-extract-and-run --smoke-test "$clip"
weston --backend=headless-backend.so --socket=vortex-test --idle-time=0 >"$XDG_RUNTIME_DIR/weston.log" 2>&1 &
weston_pid=$!
for i in {1..50}; do
  [[ -S "$XDG_RUNTIME_DIR/vortex-test" ]] && break
  sleep 0.1
done
WAYLAND_DISPLAY=vortex-test QT_QPA_PLATFORM=wayland timeout 45 \
  "$image" --appimage-extract-and-run --smoke-test "$clip"
kill "$weston_pid"
flatpak remote-add --user --if-not-exists flathub https://dl.flathub.org/repo/flathub.flatpakrepo
flatpak install --user --noninteractive --no-related flathub org.freedesktop.Platform//25.08
flatpak install --user --noninteractive --bundle VortexMedia.flatpak
timeout 45 flatpak run --user --filesystem="$PWD:ro" --env=QT_XCB_GL_INTEGRATION=none \
  "$app" --smoke-test "$clip"
flatpak uninstall --user --noninteractive "$app"
