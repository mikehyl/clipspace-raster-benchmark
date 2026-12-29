"""Reproduce a run in a disposable offline Docker container. No host mounts."""

import argparse
import json
from pathlib import Path
import shlex
import subprocess

ROOT = Path(__file__).resolve().parents[1]
IMAGE = "clipspace-benchmark:1.0"
VARIANTS = ("starter", "reference", "trial")


def invoke(cmd, log, *, show=True):
    print("$ " + shlex.join(cmd), file=log, flush=True)
    proc = subprocess.run(cmd, cwd=ROOT, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                          encoding="utf-8", errors="replace", timeout=180)
    print(proc.stdout, file=log, end="", flush=True)
    if proc.stderr:
        print(proc.stderr, file=log, end="", flush=True)
    if show or proc.returncode:
        print(proc.stdout + proc.stderr, end="")
    proc.check_returncode()
    return proc.stdout.strip()


def evaluate(name, output_root):
    dest = output_root / name
    dest.mkdir(exist_ok=True, parents=True)
    relative = dest.relative_to(ROOT).as_posix()
    with (dest / "run.log").open("w", encoding="utf-8", newline="\n") as log:
        def docker(*args, show=False):
            return invoke(["docker", *args], log, show=show)

        docker("version", "--format", "Docker client {{.Client.Version}} server {{.Server.Version}}")
        docker("build", "--network", "none", "--quiet", "-t", IMAGE, "environment")
        cid = docker("run", "-d", "--network", "none", "--cpus", "2", "--memory", "1g",
                     "--pids-limit", "64", "--cap-drop", "ALL", "--security-opt",
                     "no-new-privileges", IMAGE, "sleep", "240")
        try:
            docker("exec", cid, "python", "-V")
            if name == "reference":
                docker("cp", "solution", cid + ":/solution")
                docker("exec", cid, "bash", "/solution/solve.sh", show=True)
                docker("exec", cid, "rm", "-r", "/solution")
            elif name == "trial":
                for file in ("raster.py", "test_regressions.py"):
                    docker("cp", "evidence/trial/candidate/" + file, cid + ":/app/" + file)
            docker("cp", "tests", cid + ":/tests")
            docker("exec", cid, "bash", "/tests/test.sh", show=True)
            docker("cp", cid + ":/logs/verifier/.", relative)
        finally:
            docker("rm", "-f", cid)
    grade = json.loads((dest / "grade.json").read_text())
    assert int((dest / "reward.txt").read_text()) == grade["reward"]
    if name == "reference" and grade["reward"] != 1:
        raise SystemExit("reference failed")
    if name == "starter" and grade["reward"] != 0:
        raise SystemExit("starter unexpectedly passed")
    if grade["summary"]["scenes_run"] != 30:
        raise SystemExit("incomplete scene suite")
    print(f"{name}: {grade['points']}/100 reward={grade['reward']}")


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("variant", choices=(*VARIANTS, "all"), nargs="?", default="all")
    ap.add_argument("--record", action="store_true", help="replace recorded evidence instead of writing replay/")
    args = ap.parse_args()
    for name in (VARIANTS if args.variant == "all" else [args.variant]):
        evaluate(name, ROOT / ("evidence" if args.record else "replay"))


if __name__ == "__main__":
    main()
