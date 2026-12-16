"""Generate multi-resolution Explorer icons using the existing Qt artwork."""
from struct import pack

from PySide6.QtCore import QBuffer, QIODevice
from vortexmedia.branding import APP_ICON
from vortexmedia.design import pix


def icon_bytes(svg):
    sizes = (16, 20, 24, 32, 40, 48, 64, 128, 256)
    directory = bytearray(pack("<HHH", 0, 1, len(sizes)))
    images = bytearray()
    offset = 6 + 16 * len(sizes)
    for size in sizes:
        buffer = QBuffer()
        buffer.open(QIODevice.WriteOnly)
        if not pix(svg, size).save(buffer, "PNG"):
            raise RuntimeError(f"Failed to render {size}px icon")
        data = bytes(buffer.data())
        # ICO stores a 256-pixel dimension as a zero byte.
        dim = size % 256
        directory += pack("<BBBBHHII", dim, dim, 0, 0, 1, 32, len(data), offset + len(images))
        images += data
    return directory + images


def build_icons(stage):
    data = icon_bytes(APP_ICON)
    for filename in ("VortexMedia.ico", "VortexVideo.ico"):
        (stage / filename).write_bytes(data)
