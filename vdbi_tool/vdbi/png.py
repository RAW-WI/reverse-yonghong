"""Minimal PNG writer (no third-party deps) for page thumbnails.

The exported template jar always carries a thumbnail at
``template_path/<pageId>.png``; the import preview uses it.  We do not render
the real page, so we emit a flat placeholder whose size mirrors the page.
"""
import struct
import zlib


def _chunk(tag: bytes, data: bytes) -> bytes:
    return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)


def solid(width: int, height: int, rgb=(238, 242, 247)) -> bytes:
    """Return a valid RGB PNG filled with ``rgb``."""
    width = max(1, int(width))
    height = max(1, int(height))
    raw = (b"\x00" + bytes(rgb) * width) * height
    ihdr = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
    return (
        b"\x89PNG\r\n\x1a\n"
        + _chunk(b"IHDR", ihdr)
        + _chunk(b"IDAT", zlib.compress(raw, 9))
        + _chunk(b"IEND", b"")
    )
