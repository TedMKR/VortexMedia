<p align="center">
  <img src="docs/icon.svg" width="80" height="80" alt="">
</p>

<h1 align="center">VortexMedia</h1>

<p align="center">
  A local video player for Windows, macOS and Linux that remembers where you left off.
</p>

<p align="center">
  <strong><a href="https://github.com/TedMKR/VortexMedia/releases/latest/download/VortexMedia-Setup-x64.exe">Windows x64</a></strong>
  · <strong><a href="https://github.com/TedMKR/VortexMedia/releases/latest/download/VortexMedia-macOS-universal.zip">macOS Universal</a></strong>
  · <strong><a href="https://github.com/TedMKR/VortexMedia/releases/latest/download/VortexMedia-x86_64.AppImage">Linux AppImage</a></strong>
  · <strong><a href="https://github.com/TedMKR/VortexMedia/releases/latest/download/VortexMedia.flatpak">Linux Flatpak</a></strong>
</p>

<p align="center">
  <a href="https://github.com/TedMKR/VortexMedia/releases/latest">Release notes</a>
  · <a href="https://github.com/TedMKR/VortexMedia/releases/latest/download/SHA256SUMS">Windows SHA-256</a>
  · <a href="https://github.com/TedMKR/VortexMedia/releases/latest/download/SHA256SUMS-Linux">Linux SHA-256</a>
  · <a href="https://github.com/TedMKR/VortexMedia/releases/latest/download/SHA256SUMS-macOS">macOS SHA-256</a>
  · <a href="LICENSE">MIT license</a>
</p>

<p align="center">
  <a href="docs/screenshots/skip-intro.png"><img src="docs/screenshots/skip-intro.png" width="100%" alt="Video playback with the Skip intro button above the controls"></a>
</p>

<p align="center">
  <a href="docs/screenshots/audio-subtitles.png"><img src="docs/screenshots/audio-subtitles.png" width="49%" alt="Audio tracks and subtitles in Russian and English"></a>
  <a href="docs/screenshots/playlist.png"><img src="docs/screenshots/playlist.png" width="49%" alt="Playlist editor with the current episode highlighted"></a>
</p>

<p align="center">
  <a href="docs/screenshots/language.png"><img src="docs/screenshots/language.png" width="49%" alt="Interface language menu with Russian, English and Simplified Chinese"></a>
  <a href="docs/screenshots/equalizer.png"><img src="docs/screenshots/equalizer.png" width="49%" alt="Nine-band equalizer with the Cinema preset enabled"></a>
</p>

## Start watching

Drop a video onto the window or press **Ctrl+O**. VortexMedia queues the other videos in the same folder by name. Switch between them with **Ctrl+←** and **Ctrl+→**. When you return to a video, choose **Resume** or **Start over**.

- **Mini player** — Press **Ctrl+M** to keep the video above other windows. Drag the picture to move it or resize from any edge. Press **Esc** to return.
- **Playlists** — Press **P** to add files or folders, reorder videos by dragging them, and save an M3U or M3U8 playlist.
- **Audio and subtitles** — Press **T** to switch tracks, check the audio bitrate, or load SRT, ASS, or SSA subtitles. External subtitles display as plain text.
- **Playback** — Drag the timeline to preview frames. Right-click to change speed or lower the display resolution. The original file stays untouched.

Choose **English**, **Русский**, or **简体中文** under **… → Interface language**.

## Equalizer

Open **… → Equalizer** and turn on the switch. Adjust nine bands from 62 Hz to 16 kHz by up to 12 dB, or choose **Flat**, **Voice**, **Bass** or **Cinema** from the preset dropdown. Double-click a slider to center it. **Off** preserves your settings for comparison and **Reset** returns all bands to zero. Changes take effect immediately and persist between sessions.

Active processing uses stereo output at 48 kHz. Flat or disabled settings use the standard audio path. If stereo float output is unavailable, playback continues with standard audio.

## Skipping intros

Put episodes from one season together. For videos at least three minutes long, VortexMedia compares the first ten minutes of audio with up to four nearby videos in the same folder and queue. It looks for approximately 10–150 seconds of matching audio. It can align two parts of a theme when one edition cuts out a middle section.

During a detected intro, click **Skip intro** in the lower right, just above the playback bar. To skip automatically once per episode load, enable **… → Skip intros automatically**. Short matches require confirmation from two other episodes before automatic skipping. With only one match you can still skip manually. After a skip, rewinding lets you watch the intro again. Turn automatic skipping off and back on to re-enable it for the current episode.

The bundled Chromaprint tool selects an audio stream independently of the playback track. Analysis runs locally in the background. Different mixes may not match, and a repeated scene can be mistaken for an intro. VortexMedia stores hashed file identifiers and match times in `intros.sqlite3` in the application data folder. You can delete this file while the player is closed to clear the cache.

Version 0.2.5 ignores older matches and misses. If detection fails, check `player.log` in the same folder (on Windows, `%LOCALAPPDATA%\VortexMedia`). The log distinguishes missing tools, decoding errors, missing neighbors, unconfirmed short matches and absent matches.

## Updates

Select **… → Check for updates** to ask GitHub for the latest stable release. This sends no media paths, fingerprints or playback history. VortexMedia never checks on startup. On Windows and macOS, **Download** opens the installer or Universal ZIP in your browser. Close the player before installing. Linux users can choose a package on the release page. Flatpak opens the page directly in your browser to keep the player sandbox offline.

## Quick controls

| Action | Shortcut |
| --- | --- |
| Play or pause | Space or click the video |
| Seek 5 seconds · hold to seek faster | ← / → |
| Seek 10 seconds | J / L |
| Adjust volume · mute | ↑ / ↓ or mouse wheel · M |
| Slow down · speed up · reset | <kbd>[</kbd> <kbd>]</kbd> <kbd>0</kbd> |
| Toggle full screen | F or double-click |
| Show keyboard shortcuts | F1 |

<details>
<summary><strong>Formats and playback</strong></summary>

VortexMedia opens local MP4, MKV, WebM, AVI, MOV, M4V, WMV, FLV, MPG, and MPEG files. Playback depends on the codecs inside each file and your graphics drivers. Qt Multimedia uses FFmpeg and selects hardware decoding when available.

The player keeps Windows and the display awake during playback, including in mini mode. Pausing or stopping restores the usual idle timers.

</details>

<details>
<summary><strong>Windows x64 · Installation and updates</strong></summary>

Close the player and run the [latest installer](https://github.com/TedMKR/VortexMedia/releases/latest). It installs for the current user and leaves your default apps unchanged. The installer is unsigned, so Windows SmartScreen may show a warning. Updates are manual.

Right-click a video in File Explorer and choose **Open with → VortexMedia**. To make it the default, go to **Settings → Apps → Default apps**.

- Silent install — `VortexMedia-Setup-x64.exe /S`
- Settings and playback positions — `HKCU\Software\VortexMedia\Player`
- Log — `%LOCALAPPDATA%\VortexMedia\player.log`

</details>

<details>
<summary><strong>macOS · Apple Silicon and Intel</strong></summary>

Download the [Universal ZIP](https://github.com/TedMKR/VortexMedia/releases/latest/download/VortexMedia-macOS-universal.zip), extract it and drag **VortexMedia.app** into **Applications**. Open a video from the player, drop it onto the window or use **Open With** in Finder.

The bundle uses an ad hoc signature and has no Apple notarization. macOS may block the first launch. Verify the download against [SHA-256](https://github.com/TedMKR/VortexMedia/releases/latest/download/SHA256SUMS-macOS) and follow [Apple’s guidance for trusted apps](https://support.apple.com/102445).

To build on macOS, use the universal2 Python 3.12.10 from python.org in a virtual environment. Install Xcode Command Line Tools and run the following from the repository root.

```sh
python -m pip install --require-hashes -r macos/requirements.lock
bash macos/build.sh
bash macos/test.sh
```

</details>

<details>
<summary><strong>Linux x86-64 · AppImage and Flatpak</strong></summary>

Choose one package above and run its commands from your download folder.

**AppImage** needs no installation. It targets systems with glibc 2.35 or newer, such as Ubuntu 22.04 and Debian 12.

```sh
chmod +x VortexMedia-x86_64.AppImage
./VortexMedia-x86_64.AppImage
```

If FUSE is unavailable, run `./VortexMedia-x86_64.AppImage --appimage-extract-and-run`.

**Flatpak** adds VortexMedia to your application menu. Install Flatpak through your distribution first.

```sh
flatpak install --user ./VortexMedia.flatpak
flatpak run io.github.TedMKR.VortexMedia
```

Flatpak can read your Videos and Downloads folders. Use the file chooser for individual videos elsewhere. To queue neighboring videos in another folder, grant access as described in the [Linux guide](linux/README.md).

On Wayland, you may need to enable **Always on Top** in your window manager for the mini player.

</details>

<details>
<summary><strong>Run from source and build</strong></summary>

Release packages are built from their Git tag. Verify with `gh attestation verify FILE --repo TedMKR/VortexMedia`. Resume points and last playback times are stored locally in history.sqlite3 using hashed file paths. Existing resume points are imported on playback.

Use a Python 3.12 virtual environment. Tests require FFmpeg with libx264 on your PATH. For intro detection and its integration tests, put [fpcalc 1.6.2](https://github.com/acoustid/chromaprint/releases/tag/v1.6.2) on PATH.

```sh
python -m pip install -r requirements.txt
# Build the equalizer once for source runs (release packages include it).
# Linux
cc -O3 -shared -fPIC src/vortexmedia/equalizer.c -lm -o src/vortexmedia/vortexeq.so
# macOS: clang -O3 -dynamiclib src/vortexmedia/equalizer.c -o src/vortexmedia/vortexeq.dylib
# Windows (MinGW): gcc -O3 -shared -static-libgcc src/vortexmedia/equalizer.c -lm -o src/vortexmedia/vortexeq.dll
python player.py
python -m unittest -v
```

To build the Windows installer on Debian 13 x64, install Bash, curl, unzip, binutils, dpkg, base-files, and `gcc-mingw-w64-x86-64-win32`. Run `./build_windows.sh` to produce `dist/VortexMedia-Setup-x64.exe`.

[GitHub Actions](https://github.com/TedMKR/VortexMedia/actions/workflows/windows.yml) builds the installer on Ubuntu and tests playback, installation, Explorer integration, and removal on Windows Server 2022.

</details>

<details>
<summary><strong>License and third-party software</strong></summary>

VortexMedia code and documentation use the [MIT license](LICENSE). The installed libraries retain their own licenses and can be replaced with compatible versions. License texts are included in the installation directory.

- [Qt, PySide and Shiboken 6.8.3](https://download.qt.io/archive/qt/6.8/6.8.3/) — LGPLv3
- [Chromaprint fpcalc 1.6.2](https://github.com/acoustid/chromaprint/tree/v1.6.2) with FFmpeg — [license](docs/Chromaprint-LICENSE.md), LGPLv2.1
- [FFmpeg supplied with Qt](https://ffmpeg.org/download.html) — LGPLv2.1 or later
- [CPython 3.12.10](https://www.python.org/) — PSF
- [pysubs2 1.8.0](https://pypi.org/project/pysubs2/) and [pymediainfo 7.0.1](https://pypi.org/project/pymediainfo/) — MIT
- [MediaInfo](https://mediaarea.net/MediaInfo) — BSD-2-Clause

</details>
