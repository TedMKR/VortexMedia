"""Generate multi-resolution Explorer icons using the existing Qt artwork."""
from struct import pack

from PySide6.QtCore import QBuffer, QIODevice
from branding import APP_ICON, VIDEO_ICON
from design import pix


def write_icon(path, svg):
    sizes = (16, 20, 24, 32, 40, 48, 64, 128, 256)
    directory = bytearray(pack("<HHH", 0, 1, len(sizes)))
    images = bytearray()
    offset = 6 + 16 * len(sizes)
    for size in sizes:
        buffer = QBuffer()
        buffer.open(QIODevice.WriteOnly)
        if not pix(svg, size).save(buffer, "PNG"):
            raise RuntimeError(f"Failed to render {path}")
        data = bytes(buffer.data())
        # ICO stores a 256-pixel dimension as a zero byte.
        dim = size % 256
        directory += pack("<BBBBHHII", dim, dim, 0, 0, 1, 32, len(data), offset + len(images))
        images += data
    path.write_bytes(directory + images)


def build_icons(stage):
    write_icon(stage / "VortexMedia.ico", APP_ICON)
    write_icon(stage / "VortexVideo.ico", VIDEO_ICON)
