"""Request an idle inhibitor from the desktop portal while video plays."""
import logging
import os

from jeepney import DBusAddress, new_method_call
from jeepney.io.blocking import open_dbus_connection

PORTAL = DBusAddress("/org/freedesktop/portal/desktop",
                     bus_name="org.freedesktop.portal.Desktop",
                     interface="org.freedesktop.portal.Inhibit")
IDLE = 8
_connection = None


def keep_awake(playing):
    global _connection
    if not playing:
        if _connection is not None:
            # The portal releases all requests owned by this private connection.
            _connection.close()
            _connection = None
        return
    if _connection is not None or not os.getenv("DBUS_SESSION_BUS_ADDRESS"):
        return
    request = new_method_call(PORTAL, "Inhibit", "sua{sv}",
                              ("", IDLE, {"reason": ("s", "Video playback")}))
    try:
        _connection = open_dbus_connection()
        _connection.send(request)
    except (OSError, RuntimeError, ValueError) as exc:
        logging.warning("Desktop idle inhibition unavailable: %s", exc)
        keep_awake(False)
