"""A versioned, lossless RGB8/float64/int32 frame format and PNG diagnostics."""

import math
import struct
import zlib
from pathlib import Path

SAMPLE = struct.Struct("<BBBdi")
TOL = 1e-9


def save_frame(path, buffers):
    data = b"".join(SAMPLE.pack(*rgb, z, owner) for rgb, z, owner in zip(*buffers))
    path.write_bytes(zlib.compress(data, level=9))


def load_frame(path, count):
    data = zlib.decompress(path.read_bytes())
    assert len(data) == SAMPLE.size * count
    return [((r, g, b), z, owner) for r, g, b, z, owner in SAMPLE.iter_unpack(data)]


def diff(actual, expected):
    rgb, z, owner = actual
    color, depth, target = expected
    same_z = z == depth or math.isclose(z, depth, rel_tol=0, abs_tol=TOL)
    return (int(rgb != color) | (int(not same_z) << 1) | (int(owner != target) << 2))


def png(path, width, height, pixels, zoom=4):
    """Write an 8-bit truecolor diagnostic without any external image library."""
    def chunk(tag, body):
        return struct.pack(">I", len(body)) + tag + body + struct.pack(">I", zlib.crc32(tag + body))

    assert len(pixels) == width * height
    header = struct.pack(">IIBBBBB", width * zoom, height * zoom, 8, 2, 0, 0, 0)
    rows = []
    for j in range(height):
        row = b"".join(bytes(pixel) * zoom for pixel in pixels[j * width:(j + 1) * width])
        rows.append((b"\0" + row) * zoom)
    payload = chunk(b"IHDR", header) + chunk(b"IDAT", zlib.compress(b"".join(rows), 9))
    Path(path).write_bytes(b"\x89PNG\r\n\x1a\n" + payload + chunk(b"IEND", b""))


def gallery(out, width, height, samples, errors):
    png(out / "render.png", width, height, [pixel[0] for pixel in samples])
    depths = []
    for _, z, oid in samples:
        if oid == -1 or not math.isfinite(z):
            depths.append((0, 0, 0))
        else:
            val = int(255 * max(0, min(1, 1 - z)))
            depths.append((val, val, val))
    png(out / "depth.png", width, height, depths)
    # Red for a wrong owner, yellow for wrong depth, cyan for color alone.
    colors = [(255, 63, 77) if e & 4 else (255, 191, 50) if e & 2 else
              (25, 214, 230) if e else (16, 24, 42) for e in errors]
    png(out / "difference.png", width, height, colors)
