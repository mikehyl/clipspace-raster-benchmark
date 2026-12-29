"""Procedural inputs for dense, full-frame comparisons."""


def cases():
    """Build independent scenes covering clipping, sampling and visibility."""
    result = []
    palette = [[(0, 0, 0), (239, 71, 56), (72, 182, 236)],
               [(253, 198, 52), (93, 206, 132), (102, 59, 149)]]

    def vertex(x, y, z, w, u=0, v=0):
        return tuple(map(float, (x, y, z, w, u, v)))

    def screen(size, x, y, d, w=1, u=0, v=0):
        return vertex((2*x/size[0] - 1)*w, (1 - 2*y/size[1])*w, d*w, w, u, v)

    def add(name, group, size, triangles, note, texture=None):
        if texture is None:
            texture = [row[:] for row in palette]
        result.append(dict(name="stress-" + name, group=group,
                           args=(*size, triangles, texture), probes=[], note=note))

    size = (96, 60)
    checker = [[(246, 115 + 8*j, 56 + 4*i) if (i + j) % 2 else (14 + 3*i, 74 + 8*j, 186 + 3*i)
                for i in range(20)] for j in range(14)]
    a = screen(size, 1, 3, -.15, .625, 0, 0)
    b = screen(size, 93, 10, .72, 2.5, 1, 0)
    c = screen(size, 81, 50, .95, 2, 1, 1)
    d = screen(size, -8, 57, .35, .75, 0, 1)
    add("gallery", "uv", size, [
        (81, a, b, c), (84, a, c, d),
        (9, screen(size, 26, 48, .24, 1, .86, .23), screen(size, 51, 6, .31, 1, .86, .23),
         screen(size, 76, 53, .11, 1, .86, .23)),
        (13, screen(size, 14, 22, .12, 1, .22, .94), screen(size, 88, 30, .5, 1, .22, .94),
         screen(size, 62, 39, .18, 1, .22, .94)),
    ], "A tilted checkerboard crosses the near plane and the left side. "
       "Two solid triangles intersect it and each other at different depths.", checker)

    add("negative-w", "near", (17, 13), [
        (42, vertex(-.04, .31, -.3, -.25, -.1, .4), vertex(-.87, -.75, .45, 1, .2, 1),
         vertex(1.1, -.8, .65, 1.5, 1, .65)),
    ], "The apex starts behind the eye. The guard plane must cut both incident edges before projection.")

    add("zero-and-tiny-w", "near", (19, 11), [
        (1, vertex(-.25, .3, .1, 0, .2, .3), vertex(-.65, -.75, .5, 1, .6, .8),
         vertex(.95, -.4, .6, 1, .9, .65)),
        (2, vertex(.15, -.3, 0, 2**-40, .25, 1), vertex(-.8, .82, .4, 1, 0, 0),
         vertex(.75, .9, .6, 1, 1, .1)),
    ], "Two partially visible faces start at zero and tiny positive w. Neither apex can be divided first.")

    g = 1/32
    add("guard-equality", "near", (13, 9), [
        (32, vertex(-g, g, 0, g, 0, 1), vertex(g, g, g, g, 1, 0),
         vertex(.25*g, -g, .5*g, g, .75, .5)),
        (7, vertex(-g, -g, 0, g, 1, 0), vertex(0, 0, 0, g/2, 1, 0),
         vertex(g, -g, 0, g, 1, 0)),
    ], "All vertices of one face lie on the minimum-w plane. The other face clips to a line.")

    a = vertex(-2.1, 1.3, -.3, .7, -.2, .05)
    b = vertex(2.2, 1.6, .37, 1.1, 1.1, -.1)
    c = vertex(2.7, -2.2, 2.45, 1.9, 1.3, 1.2)
    d = vertex(-1.8, -1.5, .71, 1.25, 0, 1)
    add("shared-cut", "edges", (31, 23), [(60, a, b, c), (5, c, d, a)],
        "Two stretched faces traverse their common edge in opposite directions. "
        "The original mesh crosses the side, near and far planes.")

    size = (9, 9)
    center = screen(size, 4.5, 4.5, .5, 1, 1, .75)
    corners = [screen(size, x, y, .5, 1, u, v)
               for x, y, u, v in [(0, 0, 0, 0), (9, 0, 1, 0), (9, 9, 1, 1), (0, 9, 0, 1)]]
    add("four-way-vertex", "edges", size, [
        (20 - i, center, corners[i], corners[(i + 1) % 4]) for i in range(4)
    ], "Four triangles meet at a pixel center. Both diagonals run through other centers.")

    size = (16, 8)
    add("subpixel-ribbons", "edges", size, [
        (i, screen(size, x - delta, 0, .5, 1, 1, 0), screen(size, x + delta, 0, .5, 1, 1, 0),
         screen(size, x, 8, .5, 1, 1, 0))
        for i, (x, delta) in enumerate([(1.5, 1/1024), (5.5, 1/512), (9.5, 3/512), (13.5, 1/128)])
    ], "Two thin strips collapse on the subpixel grid. The other two straddle pixel centers.")

    size = (1, 37)
    strip = [[(i * 11, 213 - i * 7, 59)] for i in range(19)]
    add("single-column", "uv", size, [
        (4, screen(size, -1, 0, .3, 1, -3, 0), screen(size, 2, 0, .8, .25, 4, 0),
         screen(size, .5, 37, .4, 3.5, 2, 1.25)),
    ], "A single texture column and a tall one-pixel viewport expose stride and v-axis errors.", strip)

    size = (43, 1)
    strip = [[(52, i, 255 - i) for i in range(256)]]
    add("single-row", "uv", size, [
        (16, screen(size, 0, .5, .2, .125, -.1, 4), screen(size, 43, -1, .8, 2, 1.1, -4),
         screen(size, 43, 2, .2, 1, 1.1, .75)),
    ], "A wide one-row texture spans the maximum legal texture width with varying w.", strip)

    size = (16, 16)
    add("texel-boundaries", "uv", size, [
        (3, screen(size, 0, 0, .75, 1, -1/16, -1/16), screen(size, 16, 0, .75, 1, 31/16, -1/16),
         screen(size, 0, 16, .75, 1, -1/16, 31/16)),
    ], "At pixel (i,j) the coordinates are exactly (i/8,j/8). "
       "The first eight texel boundaries and the upper clamp are sampled directly.",
        [[(31*i, 31*j, 237) for i in range(8)] for j in range(8)])

    size = (16, 16)
    layers = [
        (owner, screen(size, 0, 0, .5, 1, u, v), screen(size, 16, 0, .5, 1, u, v),
         screen(size, 0, 16, .5, 1, u, v))
        for owner, u, v in [(2**31 - 1, 1, 0), (1, 0, 1), (0, .5, 1)]
    ]
    for label, draw_order in [("descending", layers), ("ascending", layers[::-1])]:
        add("coplanar-" + label, "depth", size, draw_order,
            "Dyadic barycentric weights make all three depths exactly equal. "
            "ID zero must own every covered center in either drawing order.")

    add("black-foreground", "depth", (1, 1), [
        (2**31 - 1, vertex(-1, -1, 0, 1), vertex(1, -1, 0, 1), vertex(0, 1, 0, 1)),
        (0, vertex(-1, -1, 1, 1, 1), vertex(1, -1, 1, 1, 1), vertex(0, 1, 1, 1, 1)),
    ], "The only sample has black foreground at zero depth. A bright far-plane face has the lower ID.")

    add("coincident-vertices", "robust", (11, 7), [
        (55, vertex(-1, 1, .2, 1), vertex(-1, 1, .2, 1, 1, 1), vertex(1, -1, .6, 1)),
        (56, vertex(0, 0, 0, 0), vertex(0, 0, 0, 0), vertex(0, 0, 0, 0)),
        (57, vertex(-1, 1, 1, 1), vertex(1, 1, 1, 1), vertex(0, -1, 1, 1)),
    ], "Coincident positions with different UVs and a zero homogeneous point precede a valid far face.",
        [[(203, 27, 147)]])

    add("maximum-batch", "robust", (7, 5), [
        (127 - i, vertex(-32, 32, i/4, 32, -32, -32), vertex(32, 32, i/4, 32, 32, -32),
         vertex(0, -32, i/4, 32, .4, 32)) for i in range(128)
    ], "A full batch at the coordinate limits tests large UV clamps and repeated hidden fragments.")

    return result
