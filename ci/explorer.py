"""Exercise the actual per-user Explorer registration on a Windows CI runner."""
import ctypes
import json
import shutil
import tempfile
from pathlib import Path
import subprocess
import sys
import time
import winreg

ROOT = Path(sys.argv[2])
CLIP = Path(sys.argv[3])
EXE = ROOT / 'VortexMedia.exe'
COMMAND = f'"{EXE}" "%1"'
CLASSES = r'Software\Classes'
APP = CLASSES + r'\Applications\VortexMedia.exe'
TYPE = CLASSES + r'\VortexMedia.Video'
CAPS = r'Software\VortexMedia\Capabilities'
EXTENSIONS = '.mp4 .mov .avi .mkv .webm .wmv .flv .mpg .mpeg .m4v'.split()


def value(key, name=''):
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, key) as handle:
            return winreg.QueryValueEx(handle, name)[0]
    except FileNotFoundError:
        return None


def defaults():
    base = r'Software\Microsoft\Windows\CurrentVersion\Explorer\FileExts'
    return {ext: [value(fr'{CLASSES}\{ext}'), value(fr'{base}\{ext}\UserChoice', 'ProgId')]
            for ext in EXTENSIONS}


def check_registration(installed):
    def check(key, name, expected):
        actual = value(key, name)
        target = expected if installed else None
        if actual != target:
            raise AssertionError(f'{key} [{name}] expected {target!r}, got {actual!r}')

    check(r'Software\RegisteredApplications', 'VortexMedia', CAPS)
    check(CAPS, 'ApplicationName', 'VortexMedia')
    check(APP, 'FriendlyAppName', 'VortexMedia')
    check(TYPE + r'\DefaultIcon', '', str(ROOT / 'VortexVideo.ico') + ',0')
    for key in (APP, TYPE):
        check(key + r'\shell\open\command', '', COMMAND)
    verb_text = {
        'ru': 'Открыть в VortexMedia',
        'en': 'Open with VortexMedia',
        'zh_CN': '使用 VortexMedia 打开',
    }[sys.argv[4]] if installed else None
    for ext in EXTENSIONS:
        check(APP + r'\SupportedTypes', ext, '')
        check(CAPS + r'\FileAssociations', ext, 'VortexMedia.Video')
        check(fr'{CLASSES}\{ext}\OpenWithProgids', 'VortexMedia.Video', '')
        verb = fr'{CLASSES}\SystemFileAssociations\{ext}\shell\VortexMedia'
        check(verb, 'MUIVerb', verb_text)
        check(verb, 'Icon', f'{EXE},0')
        check(verb + r'\command', '', COMMAND)


def launch(clip):
    # Use the registered command as a Unicode command line, with a different
    # working directory from the application and spaces in the media path.
    key = fr'{CLASSES}\SystemFileAssociations\{clip.suffix}\shell\VortexMedia\command'
    command = value(key).replace('%1', str(clip))
    user32 = ctypes.WinDLL('user32')
    user32.FindWindowW.restype = ctypes.c_void_p
    proc = subprocess.Popen(command, cwd=clip.parent)
    try:
        deadline = time.monotonic() + 20
        title = clip.name + ' — VortexMedia'
        while time.monotonic() < deadline:
            if proc.poll() is not None:
                raise RuntimeError(f'Player exited early: {proc.returncode}')
            hwnd = user32.FindWindowW(None, title)
            if hwnd:
                pid = ctypes.c_ulong()
                user32.GetWindowThreadProcessId(ctypes.c_void_p(hwnd), ctypes.byref(pid))
                if pid.value == proc.pid:
                    time.sleep(1)
                    user32.PostMessageW(ctypes.c_void_p(hwnd), 0x0010, 0, 0)  # WM_CLOSE
                    if proc.wait(timeout=10) != 0:
                        raise RuntimeError('Failed to close the player')
                    return
            time.sleep(0.2)
        raise TimeoutError('Window did not open the selected video')
    finally:
        if proc.poll() is None:
            proc.kill()
            proc.wait()


if __name__ == '__main__':
    snapshot = CLIP.with_suffix('.json')
    phase = sys.argv[1]
    if phase == 'snapshot':
        snapshot.write_text(json.dumps(defaults()))
    else:
        if defaults() != json.loads(snapshot.read_text()):
            raise AssertionError('Installer changed an existing file association')
        check_registration(phase == 'installed')
        if phase == 'installed':
            # A new file on each pass avoids the resume dialog after reinstall.
            with tempfile.TemporaryDirectory(dir=CLIP.parent) as folder:
                launch(Path(shutil.copy(CLIP, folder)))
