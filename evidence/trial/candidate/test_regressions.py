"""Numerical visibility and texture regressions using small clip-space scenes."""

import math
import unittest

import raster


BLACK = (0, 0, 0)
RED = (240, 10, 1)
GREEN = (5, 160, 40)
BLUE = (4, 12, 230)
WHITE = (255, 255, 255)
TEXTURE = [[RED, GREEN], [BLUE, WHITE]]
INF = math.inf


def _flat(primitive, z, u, v):
    return (primitive, (-1., 1., z, 1., u, v), (1., 1., z, 1., u, v), (-1., -1., z, 1., u, v))


class VisibilityTests(unittest.TestCase):
    def test_fresh_clear_buffers(self):
        first = raster.render(3, 2, [], TEXTURE)
        second = raster.render(3, 2, [], TEXTURE)
        for a, b in zip(first, second):
            self.assertIsNot(a, b)
        self.assertEqual(second, ([BLACK] * 6, [INF] * 6, [-1] * 6))

    def test_near_plane_crossing(self):
        # In normalized screen coordinates depth is u + v - 1/2.
        a = (-1., 1., -0.5, 1., 0., 0.)
        b = (1., 1., 0.5, 1., 1., 0.)
        c = (-1., -1., 0.5, 1., 0., 1.)
        rgb, depth, owner = raster.render(4, 4, [(9, a, b, c)], TEXTURE)
        self.assertEqual(owner, [-1, 9, 9, -1, 9, 9, -1, -1, 9, -1, -1, -1] + [-1] * 4)
        self.assertEqual(rgb, [BLACK, RED, GREEN, BLACK, RED, RED, BLACK, BLACK, BLUE] + [BLACK] * 7)
        self.assertEqual(depth, [INF, 0., 0.25, INF, 0., 0.25, INF, INF, 0.25] + [INF] * 7)

    def test_far_plane_crossing(self):
        a = (-1., 1., 1.5, 1., 0., 0.)
        b = (1., 1., 0.5, 1., 1., 0.)
        c = (-1., -1., 0.5, 1., 0., 1.)
        rgb, depth, owner = raster.render(4, 4, [(0, a, b, c)], TEXTURE)
        self.assertEqual(owner[:4], [-1, 0, 0, -1])
        self.assertEqual(depth[:4], [INF, 1., 0.75, INF])
        self.assertEqual(rgb[:4], [BLACK, RED, GREEN, BLACK])

    def test_zero_w_crossing(self):
        # The w guard cuts the two descending edges at their midpoints.
        s = 1 / 16
        a = (0., -s / 2, 0., 0., 0.5, 1.)
        b = (-s, s, s / 2, s, 0., 0.)
        c = (s, s, s / 2, s, 1., 0.)
        result = raster.render(2, 4, [(3, a, b, c)], TEXTURE)
        self.assertEqual(result, ([RED, GREEN] + [BLACK] * 6, [0.5] * 2 + [INF] * 6, [3, 3] + [-1] * 6))

    def test_shared_diagonal_both_windings(self):
        # The lower-right face owns all three diagonal centers, even with the larger ID.
        _, a, b, c = _flat(2, 0.25, 0., 0.)
        d = (1., -1., 0.25, 1., 1., 1.)
        e = (-1., -1., 0.25, 1., 1., 1.)
        f = (1., 1., 0.25, 1., 1., 1.)
        for faces in ([(2, a, b, c), (8, d, e, f)], [(8, d, f, e), (2, a, c, b)]):
            rgb, depth, owner = raster.render(3, 3, faces, TEXTURE)
            self.assertEqual(owner, [2, 2, 8, 2, 8, 8, 8, 8, 8])
            self.assertEqual(rgb, [RED, RED, WHITE, RED] + [WHITE] * 5)
            for value in depth:
                self.assertAlmostEqual(value, 0.25, delta=1e-9)

    def test_unequal_w(self):
        a = (-1., 1., 0.25, 1., 0., 0.)
        b = (4., 4., 3., 4., 1., 0.)
        c = (-2., -2., 1., 2., 0., 1.)
        texture = [[(x, y, 100) for x in range(4)] for y in range(5)]
        rgb, depth, owner = raster.render(4, 4, [(13, a, b, c)], texture)
        # At (2,0) the affine weights are (2,5,1)/8 and UV is (5,2)/15.
        self.assertEqual((rgb[2], depth[2], owner[2]), ((1, 0, 100), 19 / 32, 13))
        self.assertEqual((rgb[8], depth[8], owner[8]), ((0, 2, 100), 15 / 32, 13))

    def test_hidden_surfaces_and_exact_ties(self):
        far = _flat(1, math.nextafter(0.5, 1.), 1., 1.)
        high = _flat(21, 0.5, 0., 0.)
        low = _flat(12, 0.5, 0., 1.)
        expected = ([BLUE] + [BLACK] * 3, [0.5] + [INF] * 3, [12, -1, -1, -1])
        for faces in ([far, high, low], [low, high, far], [high, far, low]):
            self.assertEqual(raster.render(2, 2, faces, TEXTURE), expected)

    def test_degenerate_after_snapping(self):
        a = (-0.0005, 1., 0.5, 1., 0., 0.)
        b = (0.0005, 1., 0.5, 1., 0., 0.)
        c = (0., -1., 0.5, 1., 0., 0.)
        faces = [(2, a, b, c), (7, a, a, c)]
        self.assertEqual(raster.render(1, 1, faces, TEXTURE), ([BLACK], [INF], [-1]))

    def test_half_even_subpixel_rounding(self):
        # Both endpoints of the inclusive left edge snap from 128.5 to 128.
        a = (1 / 256, 1., 0.125, 1., 0., 0.)
        b = (1., 1., 0.25, 1., 1., 0.)
        c = (1 / 256, -1., 0.625, 1., 0., 1.)
        self.assertEqual(raster.render(1, 1, [(5, a, b, c)], TEXTURE), ([BLUE], [0.375], [5]))

    def test_black_foreground_and_clamp(self):
        face = _flat(0, 0., 3., -2.)
        result = raster.render(2, 2, [face], [[RED, BLACK], [BLUE, GREEN]])
        self.assertEqual(result, ([BLACK] * 4, [0., INF, INF, INF], [0, -1, -1, -1]))

    def test_horizontal_edge(self):
        above = (0., 1., 0.5, 1., 0., 0.)
        below = (0., -1., 0.5, 1., 0., 0.)
        left = (-1., 0., 0.5, 1., 1., 0.)
        right = (1., 0., 0.5, 1., 1., 0.)
        faces = [(1, above, right, left), (4, left, right, below)]
        self.assertEqual(raster.render(2, 1, faces, TEXTURE), ([GREEN] * 2, [0.5] * 2, [4] * 2))

    def test_side_clipping_and_fan(self):
        # This face contains the viewport. Its UV varies as (x, -1.5*y).
        a = (-3., -2., 0.25, 1., -3., 3.)
        b = (3., -2., 0.25, 1., 3., 3.)
        c = (0., 4., 0.25, 1., 0., -6.)
        rgb, depth, owner = raster.render(4, 2, [(6, a, b, c)], TEXTURE)
        self.assertEqual(rgb, [RED, RED, RED, GREEN, BLUE, BLUE, BLUE, WHITE])
        self.assertEqual(owner, [6] * 8)
        for value in depth:
            self.assertAlmostEqual(value, 0.25, delta=1e-9)
