"""One-command audit of the packaged benchmark and both archived answers.

Use in a clean checkout. No scores or fixtures are rewritten in evidence/.
Requires Python 3.12+ and a Linux Docker engine with the pinned base image.
"""

import hashlib
import json
from pathlib import Path
import platform
import subprocess
import sys


ROOT = Path(__file__).resolve().parents[1]
REPLAY = ROOT / "replay"
EVIDENCE = ROOT / "evidence"
EXPECTED = {"starter": (17, 0), "reference": (100, 1), "trial": (100, 1)}
SOLVERS = {"reference": "solution/src/raster.py", "trial": "evidence/trial/candidate/raster.py"}
CHANNELS = ("render.png", "depth.png", "difference.png")


def require(ok, failure):
    if not ok:
        raise RuntimeError(failure)


def load(path):
    return json.loads(path.read_text(encoding="utf-8"))


def run(script, *args):
    print("python -B tools/" + script, *args, flush=True)
    proc = subprocess.run(
        [sys.executable, "-I", "-B", str(ROOT / "tools" / script), *args],
        cwd=ROOT, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=600,
    )
    out = proc.stdout.decode("utf-8", errors="replace").replace("\r\n", "\n")
    (REPLAY / (script + ".log")).write_text(out, encoding="utf-8", newline="\n")
    # The intentionally incomplete starter prints three public assertion failures.
    # All three runs are checked against their full JSON reports below.
    if proc.returncode or (script != "replay.py" and "Traceback (most recent call last)" in out):
        print(out[-3000:])
        raise RuntimeError("Failed check: " + script)
    return out


def verify_answer(name, solution):
    # Public inputs are unchanged. The extended geometry test never loads golden frames.
    cmd = [sys.executable, "-I", "-B", "tools/check_geometry.py", solution]
    result = subprocess.run(cmd, cwd=ROOT, check=True, stdout=subprocess.PIPE, timeout=90)
    host = json.loads(result.stdout)
    saved = load(EVIDENCE / name / "geometry.json")
    digest = hashlib.sha256((ROOT / solution).read_bytes()).hexdigest()
    require(host["sha256"] == digest == saved["sha256"], name + " geometry input mismatch")
    for field in ("seed", "results", "tested_pixels"):
        require(host[field] == saved[field], name + " geometry mismatch: " + field)
    (REPLAY / name / "geometry.json").write_bytes(result.stdout.replace(b"\r\n", b"\n"))
    return host["tested_pixels"]


def main():
    require(__debug__, "Do not disable Python assertions")
    require(sys.version_info >= (3, 12), "Python 3.12+ required")
    REPLAY.mkdir(exist_ok=True)
    report_path = REPLAY / "acceptance.json"
    report = {"status": "INCOMPLETE", "python": platform.python_version(), "answers": {}}
    report_path.write_text(json.dumps(report) + "\n", encoding="utf-8")
    run("evidence.py")
    run("freeze.py")
    control = run("selfcheck.py")
    require(control.count("check=PASS") == 15, "Expected a positive control and 14 rejected variants")
    report["faults_detected"] = 14
    run("replay.py", "all")
    for name, expected in EXPECTED.items():
        old, new = EVIDENCE / name, REPLAY / name
        grade = load(new / "grade.json")
        require(grade == load(old / "grade.json"), name + " grade differs from recorded evidence")
        require((grade["points"], grade["reward"]) == expected, name + " score mismatch")
        require(grade["reward"] == int((new / "reward.txt").read_text()), name + " reward mismatch")
        for channel in CHANNELS:
            require((old / channel).read_bytes() == (new / channel).read_bytes(), name + " image: " + channel)
        summary = grade["summary"]
        require(summary["scenes_run"] == 35 and summary["probes"] == 187, name + " suite incomplete")
        result = {"points": grade["points"], "reward": grade["reward"], **summary}
        if name in SOLVERS:
            require(not grade["blockers"] and summary["scenes_passed"] == 35, name + " blocked")
            require(summary["wrong_pixels"] == summary["missed_probes"] == 0, name + " sample mismatch")
            result["additional_positions"] = verify_answer(name, SOLVERS[name])
        report["answers"][name] = result
        print(name, json.dumps(result), flush=True)
    report["status"] = "PASS"
    report_path.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8", newline="\n")
    print("PASS: benchmark replay, negative controls, geometry and trial provenance")


if __name__ == "__main__":
    main()
