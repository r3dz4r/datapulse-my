"""Replay the OPEN-MY-003 probe fixtures from an independently verified extracted archive."""
import argparse
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent


def replay(root):
    results = []
    def check(name, script, path):
        ref = json.loads((root / "logs" / (name + ".json")).read_text(encoding="utf-8"))
        run = subprocess.run([sys.executable, str(HERE / script), str(path)],
                             capture_output=True, text=True, timeout=30)
        passed = run.returncode == ref["expected_exit"]
        if run.returncode == 2:
            passed = passed and not run.stdout and bool(run.stderr) and "Traceback" not in run.stderr
        elif run.returncode == 0 and ref["expected_fields"]:
            actual = json.loads(run.stdout)
            passed = passed and all(actual.get(k) == v for k, v in ref["expected_fields"].items())
        results.append((name, bool(passed)))
    for path in sorted((root / "inputs").glob("*.json")):
        check("input-" + path.stem, "freshness.py", path)
    with tempfile.TemporaryDirectory() as tmp:
        for fixture in sorted((root / "adversarial").glob("copies-*.json")):
            spec = json.loads(fixture.read_text(encoding="utf-8"))
            folder = Path(tmp) / fixture.stem
            folder.mkdir()
            original = (root / spec["original"]).resolve()
            if not original.is_relative_to(root.resolve()):
                raise ValueError("Fixture original escapes archive")
            for name in ("REPORT.md", "source.csv", "evidence.json"):
                if name in spec["changed_utf8"]:
                    value = spec["changed_utf8"][name]
                    if value is not None:
                        (folder / name).write_bytes(value.encode("utf-8"))
                else:
                    shutil.copyfile(original / name, folder / name)
            check("tamper-" + fixture.stem[7:], "verify_evidence.py", folder)
    return results


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("extracted_archive", type=Path)
    args = parser.parse_args()
    results = replay(args.extracted_archive)
    for name, passed in results:
        print(name, "PASS" if passed else "FAIL")
    count = sum(passed for _, passed in results)
    print(f"{count}/{len(results)} expected outcomes met")
    sys.exit(0 if count == len(results) == 53 else 1)
