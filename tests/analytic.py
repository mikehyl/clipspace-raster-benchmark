"""Small scenes with independently derived pixel expectations.

Coordinates in the hand calculations are continuous screen coordinates.
The sample at pixel (i, j) has X = i + 1/2 and Y = j + 1/2. The two camera
scenes instead intersect exact rational rays with a plane in 3D.
"""

from fractions import Fraction
from math import inf


GOLD = (237, 178, 42)
BLUE = (38, 95, 211)
RED = (204, 52, 55)
GREEN = (38, 164, 109)
SWATCH = [[GOLD, BLUE], [RED, GREEN]]
TL, TR, BL, BR = (.125, .125), (.875, .125), (.125, .875), (.875, .875)


def _miss(i, j):
    return i, j, (0, 0, 0), inf, -1


def _vertex(size, x, y, depth, uv=TL, w=1.0):
    """Encode a desired screen location and normalized depth as a clip vertex."""
    width, height = size
    return tuple(map(float, ((2 * x / width - 1) * w, (1 - 2 * y / height) * w, depth * w, w, *uv)))


def _flat(size, owner, corners, depth, uv=TL):
    return (owner, *(_vertex(size, x, y, depth, uv) for x, y in corners))


def _dot(a, b):
    return sum(x * y for x, y in zip(a, b))


def _sub(a, b):
    return tuple(x - y for x, y in zip(a, b))


def _camera_case(name, group, size, points, near, texture, note):
    """Recover material coordinates from the 3D hit using a 2x2 Gram system."""
    width, height = size
    rows, cols = len(texture), len(texture[0])
    a, b, c = points
    e, f = _sub(b, a), _sub(c, a)
    normal = (e[1] * f[2] - e[2] * f[1],
              e[2] * f[0] - e[0] * f[2],
              e[0] * f[1] - e[1] * f[0])
    ee, ef, ff = _dot(e, e), _dot(e, f), _dot(f, f)
    det = ee * ff - ef * ef
    probes = []
    for j in range(height):
        for i in range(0, width, 2):
            ray = (Fraction(2 * i + 1, width) - 1,
                   1 - Fraction(2 * j + 1, height), 1)
            denom = _dot(normal, ray)
            if not denom:
                continue
            t = _dot(normal, a) / denom
            if t <= 0:
                continue
            offset = _sub(tuple(t * d for d in ray), a)
            pe, pf = _dot(offset, e), _dot(offset, f)
            u = (pe * ff - pf * ef) / det
            v = (pf * ee - pe * ef) / det
            # Coverage at boundaries is checked separately by the edge scenes.
            if u <= 0 or v <= 0 or u + v >= 1 or t == near:
                continue
            if t < near:
                probes.append(_miss(i, j))
                continue
            col, row = u * cols, v * rows
            if col.denominator == 1 or row.denominator == 1:
                continue
            rgb = texture[int(row)][int(col)]
            probes.append((i, j, rgb, float(1 - near / t), 27))

    triangle = [27]
    for (x, y, z), (u, v) in zip(points, [(0, 0), (1, 0), (0, 1)]):
        triangle.append(tuple(map(float, (x, y, z - near, z, u, v))))
    return dict(name=name, group=group, args=(*size, [tuple(triangle)], texture),
                probes=probes, note=note + " Intersect the camera ray with plane ABC. "
                "At the hit P = A + u(B-A) + v(C-A), depth is 1 - near/P.z.")


def cases():
    """Return fresh scene descriptions and (i, j, RGB, depth, owner) probes."""
    result = []
    square = (8, 8)
    right = [(0, 0), (8, 0), (0, 8)]

    def add(name, group, triangles, probes, note, size=square, texture=SWATCH):
        result.append(dict(name=name, group=group, args=(*size, triangles, texture),
                           probes=probes, note=note))

    def slope(owner, depths, uv=TL, weights=(1, 1, 1)):
        return (owner, *(_vertex(square, x, y, d, uv, w)
                         for (x, y), d, w in zip(right, depths, weights)))

    add("one-behind-near", "near", [slope(4, (-.5, .5, .5))], [
        _miss(0, 0), _miss(1, 1), (2, 2, GOLD, 1/8, 4),
        (4, 1, GOLD, 1/4, 4), (5, 1, GOLD, 3/8, 4), _miss(6, 3),
    ], "The plane d = (X + Y - 4)/8 leaves a strip between X + Y = 4 and 8.")

    add("two-behind-near", "near", [slope(7, (.5, -.5, -.5), TR)], [
        (0, 0, BLUE, 3/8, 7), (0, 2, BLUE, 1/8, 7),
        (2, 0, BLUE, 1/8, 7), _miss(1, 3), _miss(4, 1),
    ], "The plane d = (4 - X - Y)/8 leaves only the corner near the origin.")

    size = (12, 12)
    add("guard-plane", "near", [
        (9, _vertex(size, 0, 0, .5, BL, 1/64),
         _vertex(size, 12, 0, .5, BL, 1/16), _vertex(size, 0, 12, .5, BL, 1/16))
    ], [
        _miss(0, 0), _miss(3, 2), _miss(6, 0), (8, 0, RED, .5, 9),
        (8, 1, RED, .5, 9), (0, 9, RED, .5, 9), (9, 1, RED, .5, 9),
    ], "At w = 1/32 the two intersections are one third along the 3D edges. "
       "They project to (8,0) and (0,8), cutting away X + Y < 8.", size)

    checker = [[GOLD if (i + j) % 2 == 0 else BLUE for i in range(8)]
               for j in range(8)]
    result.append(_camera_case(
        "tilted-checkerboard", "uv", (16, 8),
        [(-1, 1, 1), (4, 4, 4), (-2, -2, 2)], Fraction(1, 2), checker,
        "The triangle projects to (0,0), (16,0), (0,8) with camera depths 1, 4, 2. "
        "The checker changes color with the parity of the two texel indices.",
    ))
    gradient = [[(30 * i, 50 * j, 133) for i in range(7)] for j in range(5)]
    result.append(_camera_case(
        "textured-near-cut", "near", (24, 12),
        [(-1, 1, 1), (4, 4, 4), (-4, -4, 4)], 2, gradient,
        "The near plane at camera Z = 2 cuts the two edges at projected (16,0) "
        "and (0,8). Reject any hit closer than 2 before looking up the texel.",
    ))

    size = (16, 8)
    add("rectangular-clamp", "uv", [
        (13, _vertex(size, 0, 0, .25, (-.5, -.5)),
         _vertex(size, 16, 0, .25, (1.5, -.5)),
         _vertex(size, 0, 8, .25, (-.5, 1.5)))
    ], [
        (0, 0, GOLD, .25, 13), (6, 0, GOLD, .25, 13), (7, 0, BLUE, .25, 13),
        (13, 0, RED, .25, 13), (6, 4, GREEN, .25, 13), (0, 7, GREEN, .25, 13),
        _miss(7, 4),
    ], "Here u = X/8 - 1/2 and v = Y/4 - 1/2. The first column ends at u = 1/3 "
       "and row one begins at v = 1/2. Out-of-range samples use the nearest edge.",
        size, [[GOLD, BLUE, RED], [GREEN, (98, 23, 80), (71, 7, 113)]])

    left = slope(12, (1/8, 7/8, 1/8), TL, (1, 4, 2))
    right_face = slope(3, (7/8, 1/8, 7/8), TR)
    for order, pair in [("forward", [left, right_face]), ("reverse", [right_face, left])]:
        add("crossing-" + order, "depth", pair, [
            (0, 1, GOLD, 11/64, 12), (2, 3, GOLD, 23/64, 12),
            (3, 2, GOLD, 29/64, 12), (4, 1, BLUE, 29/64, 3),
            (6, 0, BLUE, 17/64, 3), _miss(7, 3),
        ], "The depth lines 1/8 + 3X/32 and 7/8 - 3X/32 meet at X = 4. "
           "Changing w on the first face preserves that screen-space depth line.")

    opposite = [(8, 8), (0, 8), (8, 0)]
    closer = .5 - 2**-35
    add("exact-versus-close", "depth", [
        _flat(square, 8, right, .5, TL), _flat(square, 5, right, .5, TR),
        _flat(square, 19, opposite, closer, BL), _flat(square, 1, opposite, .5, BR),
    ], [
        (1, 1, BLUE, .5, 5), (4, 1, BLUE, .5, 5),
        (6, 6, RED, closer, 19), (2, 7, RED, closer, 19),
    ], "Above the diagonal, identical depths favor ID 5 over 8. Below it, "
       "a depth advantage of 2^-35 lets ID 19 beat ID 1.")

    add("shared-diagonal", "edges", [
        _flat(square, 0, [(0, 0), (8, 8), (0, 8)], .375, BL),
        _flat(square, 40, [(0, 0), (8, 8), (8, 0)], .375, TR),
    ], [
        (0, 0, BLUE, .375, 40), (3, 3, BLUE, .375, 40), (7, 7, BLUE, .375, 40),
        (1, 2, RED, .375, 0), (4, 2, BLUE, .375, 40),
    ], "After winding normalization the upper face runs up the diagonal. "
       "It owns Y = X even though the excluded face has a smaller ID.")

    a, b, c, d = (1.5, 1.5), (5.5, 1.5), (5.5, 4.5), (1.5, 4.5)
    add("half-open-box", "edges", [
        _flat(square, 7, [a, b, c], .75, BR), _flat(square, 6, [a, c, d], .75, TL),
    ], [
        (1, 1, GREEN, .75, 7), (4, 1, GREEN, .75, 7), (1, 2, GOLD, .75, 6),
        (4, 3, GREEN, .75, 7), _miss(1, 4), _miss(5, 1), _miss(5, 4),
    ], "The box covers columns 1 through 4 and rows 1 through 3. "
       "The diagonal has slope 3/4 and belongs to the upper face.")

    x = 1.5 + 1/512
    add("even-grid-tie", "edges", [
        _flat(square, 6, [(x, 0), (8, 0), (x, 8)], .25),
    ], [
        _miss(0, 2), (1, 0, GOLD, .25, 6), (1, 6, GOLD, .25, 6), _miss(7, 3),
    ], "The left edge rounds from 384.5 to even 384 in subpixels, "
       "so the centers in column 1 lie exactly on an inclusive edge.")

    add("empty-viewport", "robust", [], [_miss(0, 0), _miss(2, 6), _miss(1, 3)],
        "Without geometry all three buffers retain their clear values.", (3, 7))

    add("collapsed-faces", "robust", [
        _flat(square, 0, [(1, 1)] * 3, .5),
        _flat(square, 1, [(0, 0), (8, 8), (4, 4)], .25),
        _flat(square, 2, [(0, 0), (8, 8), (4, 4 + 1/1024)], .75),
        slope(3, (.5, .5, .5), BR, (-1, -1, -1)),
    ], [
        _miss(0, 0), _miss(3, 3), _miss(4, 4), _miss(7, 7), _miss(2, 1),
    ], "The point, line and quarter-subpixel sliver all have zero snapped area. "
       "The fourth triangle is entirely behind the w guard.")

    add("side-and-far-cut", "robust", [
        (18, _vertex(square, -8, -8, -.5), _vertex(square, 24, -8, 3.5),
         _vertex(square, -8, 24, -.5))
    ], [
        (0, 7, GOLD, 9/16, 18), (3, 7, GOLD, 15/16, 18),
        (2, 0, GOLD, 13/16, 18), _miss(4, 0), _miss(7, 7),
    ], "The oversized face spans the viewport. Its plane d = 1/2 + X/8 "
       "reaches the far limit at X = 4, leaving exactly four columns.")

    # Binary64 tests use an exact texel index or owner, not an epsilon on color.
    add("canonical-cut-coverage", "near", [
        (1, (0.9998046875000002, -1., -.25, 1., 0., 0.),
         (-0.1986328125, 1., .75, 1., 0., 0.), (1., 1., .75, 1., 0., 0.))
    ], [_miss(2, 1)],
        "Sorted B to A gives x=0.7001953125000002, mapping to subpixel 871. "
        "B maps to 410. Halfway along the clipped edge it lies at 640.5, "
        "excluding center x=640. Swapping the interpolation endpoints rounds "
        "to 870 instead and incorrectly includes the sample.", (4, 4))

    add("canonical-cut-attribute", "near", [
        (3, (-1., 1., -.25, 1., .1, 0.), (-1., -1., .75, 1., .5, 0.),
         (1., 1., .75, 1., .5, 0.))
    ], [(0, 2, (2, 2, 2), .5, 3)],
        "At (0.5,2.5), depth = -1/4 + 3/4. The canonical clip order gives "
        "the interpolated u=0.4 and floor(u*5)=2. Traversal-order clipping "
        "can put this point immediately below the texel boundary.",
        (4, 4), [[(i, i, i) for i in range(5)]])

    size = (2, 2)
    add("divide-before-weight", "uv", [
        (1, *(_vertex(size, x, y, .5, (.875, 0.), 3.) for x, y in [(0, 0), (2, 0), (0, 2)]))
    ], [(0, 0, (7, 0, 0), .5, 1)],
        "Weights (1/2,1/4,1/4) preserve (.875/3)/(1/3), selecting column 7. "
        "Replacing direct division with .875*(1/3) moves this to column 6.",
        size, [[(i, 0, 0) for i in range(8)]])

    size = (1, 1)
    full = [(0, 0), (1, 0), (.5, 1)]
    add("rounding-from-below", "uv", [
        (3, *(_vertex(size, x, y, .5, (.75, 0.), 5.) for x, y in full))
    ], [(0, 0, (2, 0, 0), .5, 3)],
        "The exact binary64 operation (.75/5)/(1/5) rounds to 0.7499999999999999. "
        "Its product with 4 is below 3. Precomputing a reciprocal and multiplying "
        "by .75 instead selects column 3.", size, [[(i, 0, 0) for i in range(4)]])

    add("neighboring-depth", "depth", [
        _flat(size, 9, full, .5, TL),
        _flat(size, 1, full, .5 + 2**-53, TR),
    ], [(0, 0, GOLD, .5, 9)],
        "Dyadic weights (1/4,1/4,1/2) preserve both depths exactly. The next "
        "binary64 value above 0.5 is farther, so the larger ID wins. The "
        "absolute tolerance for depth output cannot change exact ownership.", size)

    return result
