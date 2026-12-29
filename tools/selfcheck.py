"""Exercise the grader itself using deliberate faults in a disposable copy."""

import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
ORIGINAL = (ROOT / "solution/src/raster.py").read_text(encoding="utf-8")


def replace_once(old, replacement):
    assert ORIGINAL.count(old) == 1, old
    return ORIGINAL.replace(old, replacement)


def run_case(name, code, issue=None, *, tamper=False, empty=False, check=None):
    with tempfile.TemporaryDirectory() as tmp:
        app, out = Path(tmp) / "app", Path(tmp) / "output"
        shutil.copytree(ROOT / "environment/app", app)
        (app / "raster.py").write_text(code, encoding="utf-8")
        if not empty:
            shutil.copyfile(ROOT / "solution/src/test_regressions.py", app / "test_regressions.py")
        if tamper:
            (app / "test_public.py").write_text("# removed\n", encoding="utf-8")
        result = subprocess.run([sys.executable, "-I", "-B", str(ROOT / "tests/verify.py"), str(app), str(out)],
                                capture_output=True, text=True, timeout=30, check=True)
        report = json.loads((out / "grade.json").read_text())
        assert report["reward"] == int(name == "control"), (name, result.stdout)
        if issue:
            assert issue in report["blockers"], (name, report["blockers"])
        if check:
            assert check(report), (name, result.stdout)
        print(f"{name:<23} points={report['points']:>3} reward={report['reward']} check=PASS")


def cross_check():
    with tempfile.TemporaryDirectory() as tmp:
        app = Path(tmp)
        shutil.copyfile(ROOT / "solution/src/raster.py", app / "raster.py")
        shutil.copyfile(ROOT / "evidence/trial/candidate/test_regressions.py", app / "test_regressions.py")
        print("Trial regressions against the independent reference", flush=True)
        subprocess.run([sys.executable, "-B", "-m", "unittest", "-v", "test_regressions"],
                       cwd=app, timeout=30, check=True)


def main():
    run_case("control", ORIGINAL)
    run_case("scope", ORIGINAL, "scope: public test checksum", tamper=True)
    run_case("external dependency", "import os\n" + ORIGINAL, "raster.py: forbidden import")
    run_case("broken syntax", ORIGINAL + "\nif\n", "verification exception: SyntaxError")
    run_case("missing regressions", ORIGINAL, "regression suite", empty=True)
    run_case("covered NaN", replace_once("depth[index] = z", "depth[index] = math.nan"),
             "nonfinite or out-of-range covered depth")
    run_case("last writer wins", replace_once("if (z, face_id) < (depth[index], owner[index]):", "if True:"),
             "order or repeat dependence")
    run_case("uncut near plane", replace_once("lambda p: p[2],", "lambda p: 1.0,"),
             check=lambda r: r["scores"]["near"] < 16)
    run_case("wrong texture", replace_once("return texture[row][column]", "return texture[0][0]"),
             check=lambda r: r["scores"]["uv"] < 14)
    run_case("closed shared edges", replace_once("0 if top_left else 1", "0"),
             check=lambda r: r["scores"]["edges"] < 14)
    run_case("input mutation", replace_once("size = width * height", "triangles.reverse()\n    size = width * height"),
             "mutated input")
    run_case("precomputed color", replace_once("return texture[row][column]", "return (10, 30, 40)"),
             "texture or ID remapping")
    cross_check()


if __name__ == "__main__":
    main()
