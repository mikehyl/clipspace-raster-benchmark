"""Small scenes with independently computed pixel and depth expectations."""

import math
import unittest

import raster


RED = (220, 15, 10)
BLUE = (10, 35, 200)
SOLID = [[RED]]
GRID = [[(x, y, 100) for x in range(8)] for y in range(4)]


def corner_face(face_id, za, zb, zc, u=0.0):
    """A unit-w triangle covering the top left half of the viewport."""
    return (face_id, (-1.0, 1.0, za, 1.0, u, 0.0),
            (1.0, 1.0, zb, 1.0, u, 0.0), (-1.0, -1.0, zc, 1.0, u, 0.0))


class RasterTests(unittest.TestCase):
    def test_near_plane_includes_zero_depth(self):
        # For pixel (i, j), z = (i + j - 1) / 4. The original diagonal
        # excludes i + j == 3, and the new near edge includes i + j == 1.
        face = corner_face(6, -0.5, 0.5, 0.5)
        rgb, depth, owner = raster.render(4, 4, [face], SOLID)
        for j in range(4):
            for i in range(4):
                p = 4 * j + i
                expected = ((RED, (i + j - 1) / 4, 6) if i + j in (1, 2)
                            else ((0, 0, 0), math.inf, -1))
                self.assertEqual((rgb[p], depth[p], owner[p]), expected)

    def test_far_plane_cuts_off_outside_samples(self):
        face = corner_face(4, 0.5, 1.5, 1.5)
        _, depth, owner = raster.render(4, 4, [face], SOLID)
        self.assertEqual(owner, [4] + [-1] * 15)
        self.assertEqual(depth, [0.75] + [math.inf] * 15)

    def test_w_guard_clips_before_division(self):
        # The guard cuts both edges at t=1/2 in clip space, which projects
        # to 3/4 of the distance from the upper left corner.
        low, high = 1 / 64, 3 / 64
        face = (5, (-low, low, low / 2, low, 0.0, 0.0),
                (high, high, high / 2, high, 0.0, 0.0),
                (-high, -high, high / 2, high, 0.0, 0.0))
        _, _, owner = raster.render(4, 4, [face], SOLID)
        self.assertEqual([i for i, n in enumerate(owner) if n == 5], [2, 5, 8])

    def test_vertex_behind_eye(self):
        # The left and top clip planes meet at the projected top left corner.
        face = (10, (-1.0, 1.0, -0.5, -1.0, 0.0, 0.0),
                (1.0, 1.0, 0.5, 1.0, 0.0, 0.0),
                (-1.0, -1.0, 0.5, 1.0, 0.0, 0.0))
        _, depth, owner = raster.render(4, 4, [face], SOLID)
        indices = [i for i, n in enumerate(owner) if n == 10]
        self.assertEqual(indices, [0, 1, 2, 4, 5, 8])
        self.assertEqual([depth[i] for i in indices], [0.5] * 6)

    def test_clip_interpolates_raw_texture_coordinates(self):
        face = (2, (-1.0, 1.0, -0.5, 1.0, 0.0, 0.0),
                (2.0, 2.0, 1.0, 2.0, 1.0, 0.0),
                (-2.0, -2.0, 1.0, 2.0, 1.0, 0.0))
        rgb, depth, _ = raster.render(8, 8, [face], GRID)
        # (2.5, 2.5) lies 5/8 of the way to the diagonal, giving
        # u = (5/16) / (3/8 + 5/16) = 5/11, in texel column 3.
        self.assertEqual(rgb[18], GRID[0][3])
        self.assertEqual(depth[18], 0.125)

    def test_perspective_uv_and_screen_linear_depth(self):
        face = (9, (-1.0, 1.0, 0.25, 1.0, 0.0, 0.0),
                (4.0, 4.0, 3.0, 4.0, 1.0, 0.0),
                (-1.0, -1.0, 0.25, 1.0, 0.0, 1.0))
        rgb, depth, _ = raster.render(8, 8, [face], GRID)
        # At (4.5, 1.5) the screen weights (4, 9, 3)/16 become
        # (16, 9, 12)/37 for UV only.
        self.assertEqual(rgb[12], GRID[1][1])
        self.assertEqual(depth[12], 0.53125)

    def test_crossing_depths_and_exact_id_tie(self):
        sloped = corner_face(8, 0.0, 1.0, 0.0)
        flat = corner_face(3, 0.375, 0.375, 0.375, u=1.0)
        texture = [[RED, BLUE]]
        result = raster.render(4, 4, [sloped, flat], texture)
        self.assertEqual(result, raster.render(4, 4, [flat, sloped], texture))
        rgb, depth, owner = result
        self.assertEqual(owner[:3], [8, 3, 3])
        self.assertEqual(rgb[:3], [RED, BLUE, BLUE])
        self.assertEqual(depth[:3], [0.125, 0.375, 0.375])

    def test_small_depth_difference_beats_smaller_id(self):
        far = 0.5 + 2 ** -40
        near_face = corner_face(10, 0.5, 0.5, 0.5)
        far_face = corner_face(0, far, far, far)
        for faces in ([near_face, far_face], [far_face, near_face]):
            _, depth, owner = raster.render(4, 4, faces, SOLID)
            self.assertEqual((depth[0], owner[0]), (0.5, 10))

    def test_diagonal_has_exactly_one_owner_in_either_winding(self):
        a = (-1.0, 1.0, 0.5, 1.0, 0.0, 0.0)
        b = (1.0, 1.0, 0.5, 1.0, 0.0, 0.0)
        c = (1.0, -1.0, 0.5, 1.0, 0.0, 0.0)
        d = (-1.0, -1.0, 0.5, 1.0, 0.0, 0.0)
        for upper, lower in [((7, a, b, c), (1, a, c, d)),
                             ((7, a, c, b), (1, a, d, c))]:
            # Render separately so a depth tie cannot hide double coverage.
            up = raster.render(4, 4, [upper], SOLID)[2]
            down = raster.render(4, 4, [lower], SOLID)[2]
            for j in range(4):
                for i in range(4):
                    p = 4 * j + i
                    self.assertEqual((up[p], down[p]), (7, -1) if i >= j else (-1, 1))

    def test_horizontal_and_vertical_boundary_samples(self):
        # Rectangle bounds in pixels are [0.5, 3.5) x [0.5, 2.5).
        a = (-0.75, 0.75, 0.5, 1.0, 0.0, 0.0)
        b = (0.75, 0.75, 0.5, 1.0, 0.0, 0.0)
        c = (0.75, -0.25, 0.5, 1.0, 0.0, 0.0)
        d = (-0.75, -0.25, 0.5, 1.0, 0.0, 0.0)
        faces = [(3, a, b, c), (4, a, c, d)]
        _, _, owner = raster.render(4, 4, faces, SOLID)
        self.assertEqual([p for p, n in enumerate(owner) if n >= 0], [0, 1, 2, 4, 5, 6])

    def test_rectangular_target_and_clamped_texture(self):
        face = (0, (-1.0, 1.0, 0.0, 1.0, -0.5, 1.25),
                (1.0, 1.0, 0.0, 1.0, -0.5, 1.25),
                (-1.0, -1.0, 0.0, 1.0, -0.5, 1.25))
        rgb, _, owner = raster.render(5, 3, [face], GRID)
        self.assertEqual(owner, [0, 0, 0, 0, -1, 0, 0, -1, -1, -1, 0, -1, -1, -1, -1])
        self.assertEqual(rgb[10], GRID[3][0])

    def test_subpixel_half_tie_rounds_to_even(self):
        for offset, expected in [(0.0, 1), (2 ** -20, -1)]:
            # The left edge is at 128.5 subpixels for zero offset.
            x = -0.75 + 1 / 1024 + offset
            face = (1, (x, 1.0, 0.5, 1.0, 0.0, 0.0),
                    (1.0, 1.0, 0.5, 1.0, 0.0, 0.0),
                    (x, -1.0, 0.5, 1.0, 0.0, 0.0))
            _, _, owner = raster.render(4, 4, [face], SOLID)
            self.assertEqual(owner[0], expected)

    def test_degenerate_only_after_snapping(self):
        # The triangle surrounds a sample but all vertices snap to that sample.
        x, y, d = -0.25, 0.25, 1 / 2048
        face = (1, (x - d, y + d, 0.5, 1.0, 0.0, 0.0),
                (x + d, y + d, 0.5, 1.0, 0.0, 0.0),
                (x, y - d, 0.5, 1.0, 0.0, 0.0))
        result = raster.render(4, 4, [face], SOLID)
        self.assertEqual(result, ([(0, 0, 0)] * 16, [math.inf] * 16, [-1] * 16))


if __name__ == "__main__":
    unittest.main()
