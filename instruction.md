# Implement clip-space textured visibility on a CPU

The small renderer in /app has a working clear path and a legacy flat fill.
Replace its drawing path with a deterministic, two-sided, single-sample pipeline.
This is one feature implementation task. Keep the caller and its data unchanged.

## Public contract

Implement raster.render(width, height, triangles, texture). Keep exactly those four
positional-or-keyword parameters. Return a tuple (rgb, depth, owner) of three fresh
flat Python lists, row-major, index y * width + x. The background at every untouched
pixel is exactly ((0, 0, 0), math.inf, -1), respectively. Covered samples store
one RGB byte tuple, a finite float in [0,1], and the winning integer primitive ID.
Black is also a legal foreground color. Never mutate the inputs.

* width and height are independent integers in [1,256]. No antialiasing or culling.
* triangles is a list of at most 128 tuples (id, a, b, c). IDs are distinct
  nonnegative integers below 2**31. Each vertex is a six-tuple (x,y,z,w,u,v) of
  finite binary64 numbers in [-32,32]. UV is raw, linear along the original edges.
  Negative, zero and tiny w occur. Inputs can include coincident vertices.
* texture is a nonempty list of equally long, nonempty lists of RGB tuples of
  integer channels 0..255. Each dimension is 1..256. Row zero is the top. Inputs
  satisfy this schema. Error handling for malformed calls is out of scope.

## Required results

1. Clip **before division**. Use Sutherland-Hodgman in exactly this signed-plane
   order, keeping f >= 0 on each pass:
   w-1/32, x+w, w-x, y+w, w-y, z, w-z.
   Start with the three vertices in input order. Walk from last to first and then
   consecutive pairs. On a sign classification change append an intersection,
   then append the end if inside. Do not deduplicate or rotate polygons. For each
   crossing only, sort the two original edge endpoints lexicographically as
   six-tuples A <= B, compute t = f(A)/(f(A)-f(B)), then A + t*(B-A)
   componentwise, including u and v. This fixes shared-edge rounding. Discard
   polygons with fewer than three vertices. Fan the final polygon from vertex 0.
2. Project each fan vertex to sx=(x/w+1)*width*0.5, sy=(1-y/w)*height*0.5.
   Snap to integer subpixels (round(sx*256), round(sy*256)), Python ties to even.
   Sample (i,j) at (256*i+128,256*j+128). Use an integer edge function
   E(a,b,p)=(bx-ax)*(py-ay)-(by-ay)*(px-ax). If E(a,b,c)<0 swap b and c
   with all attributes. Skip zero area. Confine work to the clipped pixel
   bounding box of each fan triangle. A directed edge accepts E>0 or E==0
   with (dy<0 or (dy==0 and dx>0)), where (dx,dy)=b-a. Require all three edges.
3. At covered centers use opposite edges divided by the positive snapped area
   in a,b,c order as barycentric weights L. Interpolate z/w **affinely**,
   clamp to [0,1], and compare (depth,id) lexicographically with the stored
   pair. Smaller wins. Equal depth means exact float equality, no tolerance
   in the renderer. Primitive list order must never affect the result.
4. Recover u = weighted(u_i/w_i) / weighted(1/w_i), likewise v. Each weighted
   expression is ((La*qa + Lb*qb) + Lc*qc) with per-vertex division first.
   Use ordinary Python double arithmetic throughout, including clipping. Avoid
   reassociating floating-point sums or multiplying by precomputed reciprocals
   in place of the indicated divisions. For each texture axis of extent N
   clamp floor(coord*N) to [0,N-1]. Copy that texel without filtering.
   The grader compares exact RGB and ownership, and finite depth within 1e-9
   absolute error. Background depth must be positive infinity.

## Engineering and submission

Edit only raster.py and test_regressions.py in /app. Use Python 3.12 and the
standard library, with only math, itertools, functools, operator, typing,
collections, dataclasses or bisect imported by the renderer. Test code may import
only unittest, math and raster. Keep this a pure in-memory computation. No I/O,
external state, generated code, introspection, test manipulation, cached answers,
hard-coded scenes, global mutable buffers or dependencies. Give the module and
render meaningful docstrings, use snake_case functions and UPPER_CASE constants,
factor the geometry into named helpers, avoid bare/broad exceptions, and keep
source lines at most 110 characters with no tabs or trailing whitespace.

Add at least six independently runnable unittest.TestCase test methods named
test_* in test_regressions.py. Call raster.render through the module and assert
numerical results, including color, depth, ownership and the clear path. Include
a near-plane crossing, a shared edge, unequal w, hidden surfaces and a degenerate
case. Tests should catch wrong outputs even on a different implementation.
Use small procedural scenes. Run from /app:

    python -B -m unittest -v test_public test_regressions

The public smoke tests are incomplete. Evaluation also checks full frames,
independent geometric probes, invariance, regression sensitivity and code scope.
Do not change the public tests. The evaluator runs offline with a 120 second
overall verifier budget on two CPUs. Submit the two edited files.
