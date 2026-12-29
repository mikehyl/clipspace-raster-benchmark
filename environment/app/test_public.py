"""Small, visible examples of the raster.render contract."""

import math
import unittest

import raster


class Examples(unittest.TestCase):
    def setUp(self):
        self.red = (220, 20, 15)
        self.blue = (4, 8, 204)
        self.tex = [[self.red, self.blue]]
        self.a = (-1., 1., 0.5, 1., 0., 0.)
        self.b = (1., 1., 0.5, 1., 1., 0.)
        self.c = (-1., -1., 0.5, 1., 0., 1.)
        self.d = (1., -1., 0.5, 1., 1., 1.)

    def test_empty(self):
        self.assertEqual(raster.render(2, 1, [], self.tex), ([(0, 0, 0)] * 2, [math.inf] * 2, [-1] * 2))

    def test_diagonal(self):
        faces = [(2, self.a, self.b, self.c), (7, self.d, self.c, self.b)]
        rgb, z, ids = raster.render(2, 2, faces, self.tex)
        self.assertEqual(rgb, [self.red, self.blue] * 2)
        self.assertEqual(ids, [2, 7, 7, 7])
        self.assertEqual(z, [0.5] * 4)

    def test_negative_z_is_invisible(self):
        behind = tuple((x, y, -0.2, w, u, v) for x, y, _, w, u, v in (self.a, self.b, self.c))
        self.assertEqual(raster.render(3, 3, [(5, *behind)], self.tex)[2], [-1] * 9)

    def test_equal_z(self):
        faces = [(i, self.a, self.b, self.c) for i in (3, 19)]
        self.assertEqual(raster.render(3, 3, faces, self.tex)[2][0], 3)
