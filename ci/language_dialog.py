"""Check the actual NSIS picker on the Windows runner before silent installs."""
import ctypes
from ctypes import wintypes
import subprocess
import sys
import time


def check_picker(installer):
    ui = ctypes.WinDLL("user32")
    ui.FindWindowW.restype = ui.FindWindowExW.restype = wintypes.HWND
    proc = subprocess.Popen([installer])
    try:
        deadline = time.monotonic() + 15
        while time.monotonic() < deadline and proc.poll() is None:
            window = wintypes.HWND(ui.FindWindowW("#32770", "VortexMedia"))
            pid = wintypes.DWORD()
            ui.GetWindowThreadProcessId(window, ctypes.byref(pid))
            if pid.value == proc.pid:
                combo = wintypes.HWND(ui.FindWindowExW(window, None, "ComboBox", None))
                if combo and ui.SendMessageW(combo, 0x0146, 0, 0) == 3:  # CB_GETCOUNT
                    for name in ("Русский", "English", "简体中文"):
                        if ui.SendMessageW(combo, 0x0158, -1, name) == -1:  # CB_FINDSTRINGEXACT
                            raise AssertionError(f"Missing installer choice: {name}")
                    ui.PostMessageW(window, 0x0010, 0, 0)  # WM_CLOSE
                    proc.wait(timeout=10)
                    print("Verified the three interface languages in the installer")
                    return
            time.sleep(0.1)
        raise TimeoutError("Language picker did not appear")
    finally:
        if proc.poll() is None:
            proc.kill()
            proc.wait()


if __name__ == "__main__":
    check_picker(sys.argv[1])
