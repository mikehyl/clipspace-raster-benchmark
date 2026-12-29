"""Legacy CPU renderer. Replace the flat draw path with the specified pipeline."""

import math


def render(width, height, triangles, texture):
    """Return a color buffer, a depth buffer and primitive IDs."""
    size = width * height
    rgb = [(0, 0, 0)] * size
    depth = [math.inf] * size
    owner = [-1] * size
    for primitive, a, b, c in triangles:
        if min(a[3], b[3], c[3]) <= 0:
            continue
        points = [((p[0] / p[3] + 1) * width / 2, (1 - p[1] / p[3]) * height / 2) for p in (a, b, c)]
        for j in range(height):
            for i in range(width):
                edges = [
                    (x1 - x0) * (j + 0.5 - y0) - (y1 - y0) * (i + 0.5 - x0)
                    for (x0, y0), (x1, y1) in zip(points, points[1:] + points[:1])
                ]
                if min(edges) >= 0 or max(edges) <= 0:
                    index = j * width + i
                    rgb[index] = texture[0][0]
                    depth[index] = a[2] / a[3]
                    owner[index] = primitive
    return rgb, depth, owner
