# Reference solution for clip-space textured visibility

The reference files are `solution/src/raster.py` and `solution/src/test_regressions.py`.
With those two files in `/app` alongside the public tests, run the following command
from `/app` under Python 3.12.

```sh
python -B -m unittest -v test_public test_regressions
```

## Clipping and projection

`render` allocates three fresh lists for color, depth and owner. It initializes every
entry to black, positive infinity and -1, respectively. A black texel can win a sample,
so the renderer never uses color to determine visibility. It reads the input vertices
and texture without modifying them.

`_clip` applies Sutherland-Hodgman clipping in the order
`w-1/32`, `x+w`, `w-x`, `y+w`, `w-y`, `z`, `w-z`. Each pass starts with the edge from
the last vertex to the first. A change in the classification `f >= 0` emits an
intersection, followed by the destination vertex if it is inside. The first pass
keeps the surviving geometry on the positive side of the eye before any division.

For a crossing, `_intersect` orders the two six-tuples lexicographically and moves
their signed distances with them. It evaluates `t = f(A) / (f(A) - f(B))` and
`A + t * (B - A)` for all six components, including raw UV. Traversing the same
edge in reverse therefore uses the same floating-point operations. The polygon
retains its traversal order and any duplicate vertices. This fixes the fan anchor
at vertex zero, which matters because snapping can change the interpolation on
different triangulations.

Polygons with fewer than three vertices contribute nothing. For each remaining
vertex, `_project` maps the coordinates to a viewport with a downward y axis and
rounds each screen coordinate times 256 to the nearest integer, ties to even.
It separately computes `z/w`, `1/w`, `u/w` and `v/w` by division. The fan consists
of consecutive triples of indices `(0, i, i+1)` for `i` starting at 1.

## Coverage and interpolation

`_draw` skips zero snapped area and swaps the complete second and third vertices
for negative area. Every surviving triangle now has positive area. On each axis,
a pixel center lies in the snapped extent exactly when
`min_coord <= 256 * index + 128 <= max_coord`. Solving these inequalities with
integer ceiling and floor division and intersecting with the viewport gives
the inclusive bounds used by `_span`.

For an edge from `a` to `b`, let `(dx, dy) = b - a` in subpixels. Its edge value
is `dx * (py - ay) - dy * (px - ax)`. Moving right one pixel adds `-256 * dy`.
Moving down one row adds `256 * dx`. These integer increments preserve the
exact edge values throughout the box. An upward edge or a rightward horizontal
edge accepts zero. Every other edge requires at least one. Reversing a nonzero
edge reverses this choice, so adjacent triangles sharing an edge agree on which
side owns a sample on its interior.

The three unmodified opposite edge values sum to the snapped area. Dividing
each by that area gives screen weights `La, Lb, Lc`. For any projected attribute
`q`, the weighted value is evaluated in binary64 as
`W(q) = ((La * qa + Lb * qb) + Lc * qc)`. The coverage cutoffs never enter this
calculation.

Depth is `W(z/w)` clamped to `[0, 1]`. After each candidate, the stored pair is
the lexicographic minimum of all covered `(depth, id)` pairs seen so far and
the initial `(math.inf, -1)`. This makes primitive order irrelevant. Only an
exact depth tie lets the smaller ID decide.

For a winner, `_sample` computes `W(u/w) / W(1/w)` and `W(v/w) / W(1/w)`. The
denominator is positive because all surviving vertices have positive w and
the covered sample has nonnegative weights with at least one positive weight.
Each axis uses `floor(coord * extent)` clamped to the valid index range. The
selected texel, depth and ID belong to the same winner at `j * width + i`.

## Cost

Let `P = width * height`, `T` be the input triangle count and `B` be the sum
of all clipped fan triangle bounding-box pixel counts, including overlaps.
The seven fixed clipping passes bound the amount of geometry produced per
input triangle. Clearing costs `O(P)`, geometry setup costs `O(T)`, and visiting
the boxes costs `O(B)`. Total time is `O(P + T + B)`. The output occupies
`O(P)` space. Processing one primitive at a time uses `O(1)` additional space
for the fixed set of planes.

## What the regression scenes distinguish

The 13 tests call only the public renderer and derive expectations from the
scene geometry. The following examples explain how a wrong result becomes visible.

* **Near and far planes.** In the near case, depth at pixel `(i, j)` is
  `(i + j - 1) / 4`. Only the bands `i + j = 1` and `i + j = 2` survive.
  The far case leaves one sample at depth 0.75. Clamping depth without clipping
  would paint extra pixels in both cases.
* **The w guard and a vertex behind the eye.** With endpoint w values of
  `1/64` and `3/64`, the halfway cut projects three quarters of the way along
  each edge. The only covered indices are 2, 5 and 8. A separate negative-w
  case retains six samples at depth 0.5, exposing whole-face rejection.
* **Texture interpolation.** A near-plane crossing yields `u = 5/11` at
  `(2.5, 2.5)`, selecting column 3 of an eight-column texture. This checks raw
  UV at intersections. In the unequal-w scene, screen weights `(4, 9, 3)/16`
  give depth 0.53125, while UV uses weights `(16, 9, 12)/37` and selects
  column 1, row 1. Applying the same interpolation rule to both quantities fails.
* **Visibility.** A sloped face crosses a flat one at a sample center. The
  first three owners must be 8, 3 and 3 in both draw orders. A second pair
  differs in depth by `2**-40`. Treating that difference as a tie awards the
  sample to the wrong ID.
* **Boundary ownership.** The two halves of a square render separately in both
  windings, exposing gaps and double coverage that a depth test could conceal.
  A rectangle with half-pixel bounds also checks the horizontal edge rule.
* **Rectangular dimensions.** A 5 by 3 target has covered row lengths 4, 2
  and 1. UV outside both axes selects the bottom left texel of an 8 by 4 grid,
  exposing swapped dimensions, incorrect row strides and wrapping.
* **Snapping and clearing.** A left edge at 128.5 subpixels rounds to 128.
  A small positive shift moves it to 129 and changes coverage. A tiny triangle
  enclosing a center collapses to one snapped point, so all three lists must
  retain their exact background values.
