"""Two-sided, textured clip-space triangle rasterization with one sample per pixel."""

import math


CLIP_PLANES = (
    lambda p: p[3] - 1 / 32,
    lambda p: p[0] + p[3],
    lambda p: p[3] - p[0],
    lambda p: p[1] + p[3],
    lambda p: p[3] - p[1],
    lambda p: p[2],
    lambda p: p[3] - p[2],
)
SCALE = 256
HALF = SCALE // 2


def _intersection(a, b, plane):
    """Compute the same crossing in either traversal direction."""
    if b < a:
        a, b = b, a
    fa = plane(a)
    t = fa / (fa - plane(b))
    return tuple(x + t * (y - x) for x, y in zip(a, b))


def _clip(vertices):
    """Clip raw homogeneous vertices and UVs, preserving polygon traversal order."""
    for plane in CLIP_PLANES:
        result = []
        start = vertices[-1]
        inside = plane(start) >= 0
        for end in vertices:
            keep = plane(end) >= 0
            if keep != inside:
                result.append(_intersection(start, end, plane))
            if keep:
                result.append(end)
            start, inside = end, keep
        if len(result) < 3:
            return []
        vertices = result
    return vertices


def _project(vertex, width, height):
    x, y, z, w, u, v = vertex
    sx = (x / w + 1) * width * 0.5
    sy = (1 - y / w) * height * 0.5
    return round(sx * SCALE), round(sy * SCALE), z / w, u / w, v / w, 1 / w


def _edge(a, b, x, y):
    return (b[0] - a[0]) * (y - a[1]) - (b[1] - a[1]) * (x - a[0])


def _edge_steps(a, b, x, y):
    """Return initial edge value, increments per column and row, and acceptance threshold."""
    dx, dy = b[0] - a[0], b[1] - a[1]
    top_left = dy < 0 or (dy == 0 and dx > 0)
    return _edge(a, b, x, y), -dy * SCALE, dx * SCALE, 0 if top_left else 1


def _bounds(a, b, c, extent):
    """Inclusive bounds of pixel centers inside the snapped coordinate interval."""
    first = (min(a, b, c) - HALF + SCALE - 1) // SCALE
    last = (max(a, b, c) - HALF) // SCALE
    return max(0, first), min(extent - 1, last)


def _texel(coord, extent):
    return max(0, min(extent - 1, math.floor(coord * extent)))


def _draw(width, height, buffers, texture, primitive, a, b, c):
    area = _edge(a, b, c[0], c[1])
    if area == 0:
        return
    if area < 0:
        b, c = c, b
        area = -area

    left, right = _bounds(a[0], b[0], c[0], width)
    top, bottom = _bounds(a[1], b[1], c[1], height)
    if left > right or top > bottom:
        return
    x, y = left * SCALE + HALF, top * SCALE + HALF
    row_a, dx_a, dy_a, min_a = _edge_steps(b, c, x, y)
    row_b, dx_b, dy_b, min_b = _edge_steps(c, a, x, y)
    row_c, dx_c, dy_c, min_c = _edge_steps(a, b, x, y)

    rgb, depth, owner = buffers
    tex_width, tex_height = len(texture[0]), len(texture)
    for j in range(top, bottom + 1):
        ea, eb, ec = row_a, row_b, row_c
        for index in range(j * width + left, j * width + right + 1):
            if ea >= min_a and eb >= min_b and ec >= min_c:
                la, lb, lc = ea / area, eb / area, ec / area
                z = (la * a[2] + lb * b[2]) + lc * c[2]
                z = min(1.0, max(0.0, z))
                if (z, primitive) < (depth[index], owner[index]):
                    inv_w = (la * a[5] + lb * b[5]) + lc * c[5]
                    u = ((la * a[3] + lb * b[3]) + lc * c[3]) / inv_w
                    v = ((la * a[4] + lb * b[4]) + lc * c[4]) / inv_w
                    rgb[index] = texture[_texel(v, tex_height)][_texel(u, tex_width)]
                    depth[index] = z
                    owner[index] = primitive
            ea += dx_a
            eb += dx_b
            ec += dx_c
        row_a += dy_a
        row_b += dy_b
        row_c += dy_c


def render(width, height, triangles, texture):
    """Return fresh row-major lists of nearest colors, normalized depths and primitive IDs."""
    size = width * height
    buffers = ([(0, 0, 0)] * size, [math.inf] * size, [-1] * size)
    for primitive, a, b, c in triangles:
        polygon = [_project(p, width, height) for p in _clip((a, b, c))]
        for i in range(1, len(polygon) - 1):
            _draw(width, height, buffers, texture, primitive, polygon[0], polygon[i], polygon[i + 1])
    return buffers
