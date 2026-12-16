# VortexMedia for Linux x86-64

Download **one** of the two Linux packages from [release 0.1.19](https://github.com/TedMKR/VortexMedia/releases/tag/v0.1.19). The release notes link to the Linux source commit. The original tag predates this port.

## AppImage

From the folder containing the download, run

```sh
chmod +x VortexMedia-x86_64.AppImage
./VortexMedia-x86_64.AppImage
```

If FUSE is unavailable, use `./VortexMedia-x86_64.AppImage --appimage-extract-and-run`. Pass a local video path as the last argument or drop a video onto the player.

The build targets glibc-based x86-64 desktops with glibc 2.35 or newer, such as Ubuntu 22.04 and Debian 12. These are compatibility targets. The player still needs the desktop's graphics drivers and an audio service compatible with PulseAudio.

## Flatpak

Install Flatpak through your distribution, then run

```sh
flatpak install --user ./VortexMedia.flatpak
flatpak run io.github.TedMKR.VortexMedia
```

Flatpak may download the Freedesktop 25.08 runtime from Flathub. You can launch the installed app from the application menu or choose it in **Open With**.

The sandbox has read-only access to your Videos and Downloads folders. Use the file chooser for other locations. To queue neighboring files or read a playlist outside those folders, grant read access to the specific directory, for example

```sh
flatpak override --user --filesystem="/path/to/videos:ro" io.github.TedMKR.VortexMedia
```

To remove the app, run `flatpak uninstall --user io.github.TedMKR.VortexMedia`.

## Desktop behavior

- Right-click the video to select the interface language. Audio and subtitle tracks are independent of this setting.
- The desktop portal handles idle inhibition. The desktop environment can deny the request.
- Under Wayland the compositor controls window placement and stacking. Use the window manager's **Always on Top** option if needed.
- Hardware acceleration depends on the driver, codec, and Qt's FFmpeg backend.

## Build from source

Use Python 3.12 in a virtual environment on Linux x86-64. Install the dependencies listed in the [Linux workflow](../.github/workflows/linux.yml), then run these commands from the repository root.

```sh
python -m pip install -r linux/requirements.txt
python -m unittest -v
./linux/build.sh
```

Choose `./linux/build.sh appimage` or `./linux/build.sh flatpak` to build just one format. Output goes to `dist/linux/`. PyInstaller packages the same player and Qt plugins in both formats. The AppImage uses the pinned AppImage type 2 runtime.
