"""Independent checks for the clip-space rasterization task. Run python -B check_geometry.py path/to/raster.py.

The only imported submission API is render. No frozen frames or verifier code are used.
"""
from collections import Counter
from hashlib import sha256
from importlib.util import module_from_spec, spec_from_file_location
from math import inf, nextafter
from pathlib import Path
from random import Random
import json
import platform
import sys

SEED = 22810
BLACK = (0, 0, 0)
EMPTY = BLACK, inf, -1
TEXTURE = [[(x, y, x ^ y) for x in range(23)] for y in range(19)]
MAX_ID = (1 << 31) - 1


def intersect(render, rand):
    """Find the material hit by solving two homogeneous ray equations in integers.

    Points are inside the viewport on a 1/64 pixel grid. Near/far cuts project to
    midpoints. The guard divides edges in thirds, so the guard cases start on a
    3/64 grid. All artificial clip vertices then lie on the exact subpixel grid.
    This allows direct uncut ray tests without implementing clipping or edge rules.
    """
    counts = Counter()
    for index in range(1200):
        w, h = rand.choice((4, 8, 16)), rand.choice((4, 8, 16))
        category = index % 6
        du = 3 if category == 5 else 1
        xy = [(rand.randrange(64*w//du + 1)*du, rand.randrange(64*h//du + 1)*du)
              for _ in range(3)]
        weights = [1, 4, 4] if category == 5 else [2 << rand.randrange(9) for _ in range(3)]
        depths = [(0, 1, 1), (-1, 1, 1), (-1, -1, 1), (2, 0, 0), (0, 2, 2), (0, 1, 1)][category]
        verts = []
        for k, ((x, y), wi, di) in enumerate(zip(xy, weights, depths)):
            wc = wi / 64
            verts.append(((x/(32*w)-1)*wc, (1-y/(32*h))*wc, di*wc, wc, float(k==1), float(k==2)))
        rgb, depth, owner = render(w, h, [(MAX_ID, *verts)], TEXTURE)
        counts["frames"] += 1
        for pixel in range(w*h):
            x, y = 64*(pixel % w)+32, 64*(pixel // w)+32
            ax, bx, cx = [(point[0]-x)*wi for point, wi in zip(xy, weights)]
            ay, by, cy = [(point[1]-y)*wi for point, wi in zip(xy, weights)]
            # Null vector of the two equations sum b_i w_i (screen_i - sample) = 0.
            q = (bx*cy-by*cx, cx*ay-cy*ax, ax*by-ay*bx)
            if sum(q) < 0:
                q = tuple(-n for n in q)
            if not sum(q) or 0 in q:
                counts["excluded_singular_or_edge"] += 1
                continue
            actual = rgb[pixel], depth[pixel], owner[pixel]
            if min(q) < 0:
                assert actual == EMPTY, (index, pixel, actual)
                counts["outside_face"] += 1
                continue
            ww = sum(x*y for x, y in zip(q, weights))
            zz = sum(x*y*z for x, y, z in zip(q, weights, depths))
            if ww == 2*sum(q) and category == 5 or zz in (0, ww):
                counts["excluded_clip_boundary"] += 1
                continue
            if ww < 2*sum(q) or zz < 0 or zz > ww:
                assert actual == EMPTY, (index, pixel, actual)
                counts["guard_rejected" if ww < 2*sum(q) else "near_rejected" if zz < 0 else "far_rejected"] += 1
                continue
            col, colr = divmod(q[1]*23, sum(q))
            row, rowr = divmod(q[2]*19, sum(q))
            if not colr or not rowr:
                counts["excluded_texel_boundary"] += 1
                continue
            assert owner[pixel] == MAX_ID and rgb[pixel] == TEXTURE[row][col], (index, pixel, actual)
            assert abs(zz/ww-depth[pixel]) <= 1e-12, (index, pixel, actual)
            counts["visible"] += 1
    counts["tested_pixels"] = sum(counts[k] for k in
                                  ("visible", "outside_face", "near_rejected", "far_rejected", "guard_rejected"))
    return dict(counts)


def rectangles(render, rand):
    """Separate calls detect duplicate hits that a depth test could conceal."""
    counts = Counter()

    def snap(value):
        quo, rem = divmod(value, 2)
        return quo + (quo % 2)*rem

    for test_index in range(600):
        w, h = rand.choice((1, 2, 4, 8, 16, 32, 64)), rand.choice((1, 2, 4, 8, 16, 32, 64))
        if test_index == 0:
            w = h = 256

        def bounds(size):
            if test_index == 0:
                return 0, size * 512
            if test_index % 2:
                return sorted((rand.randrange(-size, size)*512+256, rand.randrange(2*size)*512+256))
            return sorted(rand.randrange(size)*512+256+rand.choice((-2, -1, 0, 1, 2)) for _ in range(2))

        x0, x1 = bounds(w)
        y0, y1 = bounds(h)
        points = [(x/(256*w)-1, 1-y/(256*h), .375, 1., 0., 0.)
                  for x, y in ((x0,y0), (x1,y0), (x1,y1), (x0,y1))]
        if rand.randrange(2):
            points = points[1:] + points[:1]
        a, b, c, d = points
        hits = []
        for face in ([a, b, c], [a, c, d]):
            rand.shuffle(face)
            hits.append(render(w, h, [(0, *face)], [[BLACK]])[2])
        for p, (top, bottom) in enumerate(zip(*hits)):
            x, y = 256*(p % w)+128, 256*(p // w)+128
            inside = snap(x0) <= x < snap(x1) and snap(y0) <= y < snap(y1)
            assert int(top == 0)+int(bottom == 0) == int(inside), (test_index, p, inside, top, bottom)
            counts["inside" if inside else "outside"] += 1
        counts["rectangles"] += 1
        counts["tested_pixels"] += w*h
    return dict(counts)


def layers(render, rand):
    """Unit-in-last-place visibility, exact ID ties and extreme texture indices."""
    counts = Counter()
    tex = [[(x, y, 255) for x in range(256)] for y in range(256)]
    for n in range(100):
        d = rand.choice((.25, .5, .75, 1.))
        near = nextafter(d, 0.)
        faces = []
        for m in range(128):
            z = near if m == 127 or (n % 2 and m == 126) else d
            oid = MAX_ID if m == 127 else m
            uv = (-32., 32.) if m == 127 else (32., -32.)
            faces.append((oid, (-1., 1., z, 1., *uv), (1., 1., z, 1., *uv), (-1., -1., z, 1., *uv)))
        for _ in range(2):
            rand.shuffle(faces)
            rgb, depth, owner = render(2, 2, faces, tex)
            winner, color = (126, tex[0][-1]) if n % 2 else (MAX_ID, tex[-1][0])
            assert list(zip(rgb, depth, owner)) == [(color, near, winner)] + [EMPTY]*3
            counts["frames"] += 1
            counts["tested_pixels"] += 4
    return dict(counts)


def run(path):
    spec = spec_from_file_location("submission", path)
    module = module_from_spec(spec)
    spec.loader.exec_module(module)
    rand = Random(SEED)
    results = {fn.__name__: fn(module.render, rand) for fn in (intersect, rectangles, layers)}
    return dict(python=platform.python_version(), seed=SEED, sha256=sha256(path.read_bytes()).hexdigest(),
                results=results, tested_pixels=sum(row["tested_pixels"] for row in results.values()))


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Do not use -O. This check requires Python assertions.")
    print(json.dumps(run(Path(sys.argv[1])), indent=2))
