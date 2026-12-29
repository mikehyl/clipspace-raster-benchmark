"""Export exact trial lineage and reviewable probe data, or verify them offline."""

import difflib
import hashlib
import json
import math
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tests"))
import analytic
import extra

TRIAL = ROOT / "evidence/trial"
SOURCE = ROOT / "environment/app"
CANDIDATE = TRIAL / "candidate"
FILES = ("raster.py", "test_regressions.py")


def ids(files):
    return {f.relative_to(ROOT).as_posix(): hashlib.sha256(f.read_bytes()).hexdigest() for f in files}


def archive(path, data):
    if sys.argv[1:] == ["--write"]:
        path.write_text(data, encoding="utf-8", newline="\n")
    elif path.read_bytes() != data.encode("utf-8"):
        raise ValueError("Evidence drift in " + path.name)


def as_json(value):
    return json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False) + "\n"


def main():
    if sys.argv[1:] not in ([], ["--write"]):
        raise SystemExit("no arguments to check, --write to export")
    patch = []
    for name in FILES:
        original = (SOURCE / name).read_text(encoding="utf-8").splitlines(True)
        answer = (CANDIDATE / name).read_text(encoding="utf-8").splitlines(True)
        patch.extend(difflib.unified_diff(original, answer, "a/" + name, "b/" + name))
    archive(TRIAL / "answer.patch", "".join(patch))
    lineage = {
        "model": "OpenAI GPT-6 (Codex, inherited model family)",
        "deployment_snapshot": None, "sampling_parameters": None,
        "fresh_context": True, "attempts_on_release_input": 1, "answer_edits_after_trial": 0,
        "input_sha256": ids([TRIAL / "prompt.txt", ROOT / "instruction.md", *sorted(SOURCE.glob("*.py"))]),
        "output_sha256": ids([TRIAL / "model_response.txt", *(CANDIDATE / f for f in FILES)]),
    }
    archive(TRIAL / "lineage.json", as_json(lineage))
    scenes = []
    for scene in analytic.cases() + extra.cases():
        probes = [[x, y, rgb, None if z == math.inf else z, oid] for x, y, rgb, z, oid in scene["probes"]]
        scenes.append(dict(name=scene["name"], group=scene["group"], size=scene["args"][:2],
                           note=scene["note"], probes=probes))
    archive(ROOT / "evidence/probes.json", as_json(scenes))
    for name in ("starter", "reference", "trial"):
        folder = ROOT / "evidence" / name
        grade = json.loads((folder / "grade.json").read_text())
        assert grade["reward"] == int((folder / "reward.txt").read_text())
        assert sum(grade["scores"].values()) == grade["points"]
        assert f"points={grade['points']}/100 reward={grade['reward']}" in (folder / "run.log").read_text()
        assert [s["name"] for s in grade["scenes"]] == [s["name"] for s in scenes]
        for kind in ("render", "depth", "difference"):
            assert (folder / (kind + ".png")).read_bytes().startswith(b"\x89PNG\r\n\x1a\n")
        print(name, "evidence checked", grade["points"], "points")
    print("trial input/output hashes, patch and probes checked")


if __name__ == "__main__":
    main()
