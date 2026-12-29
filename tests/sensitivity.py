"""Measure whether assertions actually notice four kinds of corrupted output."""

import io
import unittest


def run_suite(module, verbose=False):
    loader = unittest.TestLoader()
    suite = loader.loadTestsFromModule(module)
    buf = io.StringIO()
    result = unittest.TextTestRunner(stream=buf, verbosity=2).run(suite)
    if verbose:
        print(buf.getvalue(), end="")
    return {
        "count": result.testsRun, "skipped": len(result.skipped),
        "failures": [t.id() for t, _ in result.failures],
        "errors": [t.id() for t, _ in result.errors],
        "ok": result.wasSuccessful() and not result.skipped and not result.expectedFailures,
    }


def corrupt(real, channel):
    def mutant(*args, **kwargs):
        rgb, depth, owner = real(*args, **kwargs)
        for i, face in enumerate(owner):
            if face < 0:
                if channel == "clear":
                    rgb[i], depth[i], owner[i] = (232, 10, 33), 0.75, 33
                continue
            if channel == "rgb":
                rgb[i] = tuple(255 - v for v in rgb[i])
            elif channel == "depth":
                depth[i] = 0.0 if depth[i] >= 0.5 else 1.0
            elif channel == "owner":
                owner[i] = face ^ 1
        return rgb, depth, owner
    return mutant


def observe(real, observed):
    """Collect geometric coverage across calls, also for faces submitted separately."""
    sides = {}

    def trace(width, height, triangles, texture):
        if len(triangles) > 1 and "overlap" not in observed:
            covered = set()
            for t in triangles:
                owners = real(width, height, [t], texture)[2]
                occupied = {i for i, value in enumerate(owners) if value >= 0}
                if occupied & covered:
                    observed.add("overlap")
                    break
                covered.update(occupied)
        for _, a, b, c in triangles:
            zs = [p[2] for p in (a, b, c)]
            if min(zs) < 0 <= max(zs):
                observed.add("near")
            if len({a[3], b[3], c[3]}) > 1:
                observed.add("unequal_w")
            if min(a[3], b[3], c[3]) < 1 / 32:
                continue
            xyz = [(round((p[0] / p[3] + 1) * width * 128),
                    round((1 - p[1] / p[3]) * height * 128)) for p in (a, b, c)]
            for i in range(3):
                (ax, ay), (bx, by), (cx, cy) = xyz[i:] + xyz[:i]
                side = (bx - ax) * (cy - ay) - (by - ay) * (cx - ax)
                if side == 0:
                    observed.add("degenerate")
                    break
                if (bx, by) < (ax, ay):
                    ax, ay, bx, by, side = bx, by, ax, ay, -side
                key = (width, height, ax, ay, bx, by)
                if sides.get(key, 0) * side < 0:
                    observed.add("shared_edge")
                sides[key] = side
        return real(width, height, triangles, texture)
    return trace


def evaluate(raster, public, regressions, report):
    report["public"] = run_suite(public, True)
    if not report["public"]["ok"] or report["public"]["count"] != 4:
        report["blockers"].append("public tests")
    real = raster.render
    observed = set()
    try:
        raster.render = observe(real, observed)
        baseline = run_suite(regressions, True)
    finally:
        raster.render = real
    report["regression_coverage"] = sorted(observed)
    report["regressions"] = baseline
    if not baseline["ok"] or baseline["count"] < 6:
        report["blockers"].append("regression suite")
        return
    report["scores"]["tests"] = 2 + 2 * (len(observed) == 5)
    report["mutants"] = {}
    try:
        for channel in ("rgb", "depth", "owner", "clear"):
            raster.render = corrupt(real, channel)
            result = run_suite(regressions)
            report["mutants"][channel] = result
            if result["failures"] and not result["errors"] and result["count"] == baseline["count"]:
                report["scores"]["tests"] += 2
    finally:
        raster.render = real
