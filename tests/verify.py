"""Offline verifier. No imports from the reference solution or evidence folders."""

from collections import Counter
from copy import deepcopy
import json
import math
from pathlib import Path
import platform
import sys
import traceback

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import analytic
import audit
import extra
import frames
import sensitivity

WEIGHTS = {"near": 16, "edges": 14, "uv": 14, "depth": 14, "robust": 12}


def validate(frame, count, ids, blockers):
    if type(frame) is not tuple or len(frame) != 3:
        raise ValueError("render must return a three-tuple")
    if any(type(b) is not list or len(b) != count for b in frame):
        raise ValueError("bad buffer layout")
    for color, z, owner in zip(*frame):
        if type(color) is not tuple or len(color) != 3 or any(type(x) is not int or not 0 <= x <= 255 for x in color):
            raise ValueError("invalid RGB sample")
        if type(owner) is not int or (owner != -1 and owner not in ids):
            raise ValueError("unknown primitive")
        if type(z) is not float:
            raise ValueError("depth type")
        if owner == -1:
            if z != math.inf or color != (0, 0, 0):
                blockers.add("invalid background")
        elif not math.isfinite(z) or not 0 <= z <= 1:
            blockers.add("nonfinite or out-of-range covered depth")


def tint(rgb):
    return (rgb[2] ^ 71, rgb[0] ^ 132, rgb[1] ^ 223)


def scene_check(render, scene, out):
    name, group = scene["name"], scene["group"]
    w, h, tris, tex = scene["args"]
    expected = frames.load_frame(HERE / "golden" / (name + ".zlib"), w * h)
    issues = set()

    def checked(args):
        saved = deepcopy(args)
        result = render(*args)
        if saved != args:
            issues.add("mutated input")
        validate(result, w * h, {t[0] for t in saved[2]}, issues)
        return result

    base = checked(deepcopy(scene["args"]))
    samples = list(zip(*base))
    errors = [frames.diff(p, q) for p, q in zip(samples, expected)]
    probes = scene["probes"]
    missed = [[x, y] for x, y, rgb, z, oid in probes
              if frames.diff(samples[y * w + x], (rgb, z, oid))]
    again = checked((w, h, deepcopy(tris[::-1]), deepcopy(tex)))
    if any(a is b for a in base for b in again) or list(zip(*base)) != samples:
        issues.add("shared output storage")
    if list(zip(*again)) != samples:
        issues.add("order or repeat dependence")
    # Strictly increasing ID remap preserves every tie. The tint is bijective.
    ids = {old: i + 7001 for i, old in enumerate(sorted(t[0] for t in tris))}
    changed = [(ids[t[0]], *t[1:]) for t in tris]
    mapped = checked((w, h, changed, [[tint(c) for c in row] for row in tex]))
    remapped = [(tint(c), z, ids[i]) if i != -1 else (c, z, i) for c, z, i in samples]
    if list(zip(*mapped)) != remapped:
        issues.add("texture or ID remapping")
    if name == "stress-gallery":
        frames.gallery(out, w, h, samples, errors)
    bad = sum(bool(e) for e in errors)
    first = next((i for i, e in enumerate(errors) if e), None)
    info = {
        "name": name, "group": group, "pixels": w * h, "wrong_pixels": bad,
        "wrong_rgb": sum(bool(e & 1) for e in errors),
        "wrong_depth": sum(bool(e & 2) for e in errors),
        "wrong_owner": sum(bool(e & 4) for e in errors),
        "first_bad_xy": [first % w, first // w] if first is not None else None,
        "probes": len(probes), "missed_probes": missed, "issues": sorted(issues),
        "pass": not (bad or missed or issues),
    }
    return info


def grade(app, out, report):
    if not audit.inspect_app(app, report["scores"], report["blockers"]):
        return
    sys.path.insert(0, str(app))
    import raster
    import test_public
    import test_regressions

    cases = analytic.cases() + extra.cases()
    counts = Counter(c["group"] for c in cases)
    passed = Counter()
    faults = set()
    for case in cases:
        try:
            info = scene_check(raster.render, case, out)
        except Exception as exc:
            traceback.print_exc(file=sys.stdout)
            info = dict(name=case["name"], group=case["group"], issues=["runtime or invalid output"],
                        error=str(exc), **{"pass": False})
        report["scenes"].append(info)
        faults.update(info["issues"])
        if info["pass"]:
            passed[info["group"]] += 1
        print("PASS" if info["pass"] else "FAIL", info["name"],
              "wrong_pixels=" + str(info.get("wrong_pixels", "n/a")), *info["issues"])
    report["blockers"].extend(sorted(faults))
    for group, points in WEIGHTS.items():
        report["scores"][group] = points * passed[group] // counts[group]
        if not passed[group]:
            report["blockers"].append("no passing " + group + " scene")
    sensitivity.evaluate(raster, test_public, test_regressions, report)


def main():
    app, out = (Path(p).resolve() for p in sys.argv[1:])
    out.mkdir(parents=True, exist_ok=True)
    print("runtime", platform.python_implementation(), platform.python_version(), platform.system(), platform.machine())
    report = {
        "scores": dict.fromkeys([*WEIGHTS, "scope", "quality", "style", "tests"], 0),
        "blockers": [], "scenes": [],
    }
    try:
        grade(app, out, report)
    except Exception as exc:
        traceback.print_exc(file=sys.stdout)
        report["blockers"].append("verification exception: " + type(exc).__name__)
    report["points"] = sum(report["scores"].values())
    report["reward"] = int(report["points"] == 100 and not report["blockers"])
    scenes = report["scenes"]
    report["summary"] = {
        "scenes_passed": sum(s["pass"] for s in scenes), "scenes_run": len(scenes),
        "pixels": sum(s.get("pixels", 0) for s in scenes),
        "wrong_pixels": sum(s.get("wrong_pixels", 0) for s in scenes),
        "probes": sum(s.get("probes", 0) for s in scenes),
        "missed_probes": sum(len(s.get("missed_probes", [])) for s in scenes),
    }
    print("summary", json.dumps(report["summary"]))
    print("scores", json.dumps(report["scores"]))
    print("blockers", json.dumps(report["blockers"]))
    print(f"points={report['points']}/100 reward={report['reward']}")
    (out / "grade.json").write_text(json.dumps(report, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    (out / "reward.txt").write_text(str(report["reward"]) + "\n", encoding="ascii")


if __name__ == "__main__":
    main()
