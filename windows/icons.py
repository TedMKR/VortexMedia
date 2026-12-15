"""Generate multi-resolution Explorer icons using the existing Qt artwork."""
from struct import pack

from PySide6.QtCore import QBuffer, QIODevice
from design import LOGO, pix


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
    write_icon(stage / "VortexMedia.ico", LOGO)
    document = """<svg viewBox="0 0 96 96" xmlns="http://www.w3.org/2000/svg">
    <path fill="#222337" stroke="#b7b8d1" stroke-width="3"
          d="M20 3H59L85 29V85Q85 93 77 93H20Q12 93 12 85V11Q12 3 20 3Z"/>
    <path fill="#b7b8d1" d="M59 3V23Q59 29 65 29H85Z"/>
    <g transform="translate(12 20) scale(.72)">""" + LOGO.split(">", 1)[1].removesuffix("</svg>")
    write_icon(stage / "VortexVideo.ico", document + "</g></svg>")
