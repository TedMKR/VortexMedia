"""Trim Qt to the imports used by the application and check PE dependencies."""
import os
from pathlib import Path
import re
import shutil
import subprocess

stage = Path(os.environ["STAGE"])
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from PySide6.QtWidgets import QApplication
from vortexmedia.media import VIDEO
from windows.icons import build_icons

app = QApplication([])
build_icons(stage)
version = os.environ["VERSION"]
subprocess.run([
    "x86_64-w64-mingw32-windres", "-I", str(stage),
    "-DVERSION_NUM=" + version.replace(".", ",") + ",0",
    f'-DVERSION_STR={version}', "windows/launcher.rc", "build/launcher.o"
], check=True)
subprocess.run([
    "x86_64-w64-mingw32-gcc", "-municode", "-mwindows", "-Os", "-s", "-Wall",
    "windows/launcher.c", "build/launcher.o", stage / "python3.dll",
    "-o", stage / "VortexMedia.exe"
], check=True)
# Use the player's actual extension list for both registration and removal.
with open("build/video_types.nsh", "w") as out:
    print("!macro VideoTypes action", file=out)
    for extension in VIDEO:
        print('  !insertmacro ${action} "' + extension + '"', file=out)
    print("!macroend", file=out)
qt = stage / "PySide6"
modules = {"Core", "Gui", "Widgets", "Multimedia", "MultimediaWidgets", "Network", "Svg", "OpenGL"}
keep = {f"Qt{x}.pyd" for x in modules} | {f"Qt6{x}.dll" for x in modules}
keep.update(["plugins/tls/qschannelbackend.dll", "translations/qtbase_ru.qm", "translations/qtbase_zh_CN.qm", "pyside6.abi3.dll", "opengl32sw.dll", "plugins/platforms/qwindows.dll",
             "plugins/multimedia/ffmpegmediaplugin.dll", "plugins/styles/qmodernwindowsstyle.dll"])
for path in qt.rglob("*"):
    if path.is_dir() or path.relative_to(qt).as_posix() in keep:
        continue
    if path.suffix == ".py" and (path.parent == qt or path.parent.name == "support"):
        continue
    if path.parent == qt and path.suffix == ".dll" and path.name.startswith(
            ("msvcp", "vcruntime", "concrt", "av", "swscale", "swresample")):
        continue
    path.unlink()
for d in sorted(qt.rglob("*"), reverse=True):
    if d.is_dir() and not any(d.iterdir()):
        d.rmdir()
shutil.copytree("src/vortexmedia", stage / "src/vortexmedia",
                ignore=shutil.ignore_patterns("__pycache__", "*.pyc", "*.c", "vortexeq.*"))
subprocess.run(["x86_64-w64-mingw32-gcc", "-O3", "-shared", "-static-libgcc",
                "src/vortexmedia/equalizer.c", "-o", stage / "src/vortexmedia/vortexeq.dll", "-lm"],
               check=True)
for file in ("player.py", "README.md", "LICENSE"):
    shutil.copy(file, stage)
for license in ("LGPL-2.1", "LGPL-3", "GPL-3"):
    shutil.copy(Path("/usr/share/common-licenses")/license, stage)
files = [p for p in stage.rglob("*") if p.is_file()]
names = {p.name.lower() for p in files}
for p in files:
    if p.suffix not in (".pyd", ".dll", ".exe"):
        continue
    pe = subprocess.check_output(["objdump", "-p", p], text=True, errors="replace")
    for dep in re.findall(r"DLL Name: (\S+)", pe.lower(), flags=re.I):
        if dep.startswith(("qt6", "shiboken", "pyside", "python", "msvcp140", "vcruntime140",
                           "avcodec", "avformat", "avutil", "swscale", "swresample")) and dep not in names:
            raise RuntimeError(f"{p} needs {dep}")
with open("build/uninstall.nsh", "w") as out:
    for p in files:
        print(r'Delete "$INSTDIR' + "\\" + str(p.relative_to(stage)).replace("/", "\\") + '"', file=out)
    for p in sorted(stage.rglob("*"), reverse=True):
        if p.is_dir():
            print(r'RMDir "$INSTDIR' + "\\" + str(p.relative_to(stage)).replace("/", "\\") + '"', file=out)
