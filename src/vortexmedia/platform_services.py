import logging
import os
import sys

ES_CONTINUOUS = 0x80000000
ES_SYSTEM_REQUIRED = 0x00000001
ES_DISPLAY_REQUIRED = 0x00000002


def keep_awake(playing):
    """Set and clear the idle request on the same Qt GUI thread."""
    if sys.platform == "linux":
        from .linux_idle import keep_awake as inhibit_idle
        return inhibit_idle(playing)
    if sys.platform != "win32":
        return
    import ctypes
    flags = ES_CONTINUOUS
    if playing:
        flags |= ES_SYSTEM_REQUIRED | ES_DISPLAY_REQUIRED
    if not ctypes.windll.kernel32.SetThreadExecutionState(ctypes.c_uint32(flags)):
        logging.warning("SetThreadExecutionState failed for flags %#x", flags)


def default_apps():
    uri = "ms-settings:defaultapps"
    if sys.getwindowsversion().build >= 22621:
        uri += "?registeredAppUser=VortexMedia"
    os.startfile(uri)
