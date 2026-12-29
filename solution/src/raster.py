"""Single-sample, two-sided rasterization of textured clip-space triangles."""

import math


_STEP = 256
_HALF = _STEP // 2

# Signed distances up to scale. Zero is inside, including at the w guard.
_PLANES = (
    lambda p: p[3] - 1 / 32,
    lambda p: p[0] + p[3],
    lambda p: p[3] - p[0],
    lambda p: p[1] + p[3],
    lambda p: p[3] - p[1],
    lambda p: p[2],
    lambda p: p[3] - p[2],
)


def _intersect(a, b, fa, fb):
    # Adjacent faces can traverse a shared edge in opposite directions.
    # Canonicalize just this calculation, preserving polygon traversal order.
    if b < a:
        a, b = b, a
        fa, fb = fb, fa
    t = fa / (fa - fb)
    return tuple(x + t * (y - x) for x, y in zip(a, b))


def _clip(a, b, c):
    """Clip all six attributes before perspective division."""
    polygon = [tuple(a), tuple(b), tuple(c)]
    for distance in _PLANES:
        if not polygon:
            break
        output = []
        previous = polygon[-1]
        fp = distance(previous)
        for current in polygon:
            fc = distance(current)
            if (fp >= 0) != (fc >= 0):
                output.append(_intersect(previous, current, fp, fc))
            if fc >= 0:
                output.append(current)
            previous, fp = current, fc
        polygon = output
    return polygon


def _project(vertex, width, height):
    x, y, z, w, u, v = vertex
    sx = (x / w + 1) * width * 0.5
    sy = (1 - y / w) * height * 0.5
    return round(sx * _STEP), round(sy * _STEP), z / w, 1 / w, u / w, v / w


def _span(a, b, c, size):
    """Inclusive pixel indices whose centers lie within the projected extent."""
    first = (min(a, b, c) - _HALF + _STEP - 1) // _STEP
    last = (max(a, b, c) - _HALF) // _STEP
    return max(0, first), min(size - 1, last)


def _edge(a, b, x, y):
    """Edge value at the first sample, x and y increments, and coverage cutoff."""
    dx, dy = b[0] - a[0], b[1] - a[1]
    value = dx * (y - a[1]) - dy * (x - a[0])
    top_left = dy < 0 or (dy == 0 and dx > 0)
    # Keep coverage bias out of the barycentrics. Edge values are integers.
    return value, -dy * _STEP, dx * _STEP, 0 if top_left else 1


def _sample(texture, a, b, c, wa, wb, wc):
    reciprocal_w = (wa * a[3] + wb * b[3]) + wc * c[3]
    u = ((wa * a[4] + wb * b[4]) + wc * c[4]) / reciprocal_w
    v = ((wa * a[5] + wb * b[5]) + wc * c[5]) / reciprocal_w
    tw, th = len(texture[0]), len(texture)
    column = min(tw - 1, max(0, math.floor(u * tw)))
    row = min(th - 1, max(0, math.floor(v * th)))
    return texture[row][column]


def _draw(width, height, buffers, texture, face_id, a, b, c):
    area = (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])
    if area == 0:
        return
    if area < 0:
        b, c = c, b
        area = -area

    left, right = _span(a[0], b[0], c[0], width)
    top, bottom = _span(a[1], b[1], c[1], height)
    if left > right or top > bottom:
        return

    x, y = left * _STEP + _HALF, top * _STEP + _HALF
    row_a, ax, ay, cutoff_a = _edge(b, c, x, y)
    row_b, bx, by, cutoff_b = _edge(c, a, x, y)
    row_c, cx, cy, cutoff_c = _edge(a, b, x, y)
    rgb, depth, owner = buffers
    for j in range(top, bottom + 1):
        ea, eb, ec = row_a, row_b, row_c
        start = j * width + left
        for index in range(start, start + right - left + 1):
            if ea >= cutoff_a and eb >= cutoff_b and ec >= cutoff_c:
                wa, wb, wc = ea / area, eb / area, ec / area
                # z/w is already a screen-linear quantity.
                z = (wa * a[2] + wb * b[2]) + wc * c[2]
                z = min(1.0, max(0.0, z))
                if (z, face_id) < (depth[index], owner[index]):
                    depth[index] = z
                    owner[index] = face_id
                    rgb[index] = _sample(texture, a, b, c, wa, wb, wc)
            ea += ax
            eb += bx
            ec += cx
        row_a += ay
        row_b += by
        row_c += cy


def render(width, height, triangles, texture):
    """Return flat row-major RGB, depth and face ID lists.

    Each triangle is (face_id, a, b, c). Vertices contain clip coordinates
    (x, y, z, w) followed by raw (u, v). Texture rows run from top to bottom.
    """
    size = width * height
    buffers = ([(0, 0, 0)] * size, [math.inf] * size, [-1] * size)
    for face_id, a, b, c in triangles:
        polygon = _clip(a, b, c)
        if len(polygon) < 3:
            continue
        points = [_project(p, width, height) for p in polygon]
        for i in range(1, len(points) - 1):
            _draw(width, height, buffers, texture, face_id,
                  points[0], points[i], points[i + 1])
    return buffers
