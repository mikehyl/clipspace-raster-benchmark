"""Maintainer-only fixture generation. Always check independent probes first."""

from pathlib import Path
import sys
import tempfile
import zlib

ROOT = Path(__file__).resolve().parents[1]
TESTS = ROOT / "tests"
sys.path[:0] = [str(TESTS), str(ROOT / "solution" / "src")]
import analytic
import extra
import frames
import raster


def freeze(target):
    scenes = analytic.cases() + extra.cases()
    assert len(set(c["name"] for c in scenes)) == len(scenes)
    target.mkdir(exist_ok=True)
    probes = 0
    for scene in scenes:
        w, h, tris, _ = scene["args"]
        assert all(type(v) is tuple and len(v) == 6 and all(type(x) is float and -32 <= x <= 32 for x in v)
                   for tri in tris for v in tri[1:]), scene["name"]
        frame = raster.render(*scene["args"])
        pixels = list(zip(*frame))
        assert len(pixels) == w * h
        for x, y, rgb, z, oid in scene["probes"]:
            assert frames.diff(pixels[y * w + x], (rgb, z, oid)) == 0, (scene["name"], x, y)
            probes += 1
        frames.save_frame(target / (scene["name"] + ".zlib"), frame)
    print(f"checked {probes} independent probes and generated {len(scenes)} frames")


def main():
    actual = TESTS / "golden"
    if sys.argv[1:] == ["--write"]:
        freeze(actual)
        return
    if sys.argv[1:]:
        raise SystemExit("use no arguments to verify, or --write to regenerate")
    with tempfile.TemporaryDirectory() as tmp:
        candidate = Path(tmp)
        freeze(candidate)
        assert {p.name for p in candidate.iterdir()} == {p.name for p in actual.iterdir()}
        for p in candidate.iterdir():
            # Deflate encodings can differ between zlib releases.
            assert zlib.decompress(p.read_bytes()) == zlib.decompress((actual / p.name).read_bytes())
    print("all uncompressed samples match the frozen fixtures")


if __name__ == "__main__":
    main()
