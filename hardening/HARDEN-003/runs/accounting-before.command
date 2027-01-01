python3 -B - <<'PY'
from pathlib import Path
import shutil
import sys
import tempfile

old = Path("hardening/HARDEN-001")
sys.path.insert(0, str(old / "scripts"))
import results
assert Path(results.__file__).resolve() == (old / "scripts/results.py").resolve()
inventory = Path("/home/redza/.worktrees/wt-dp-harden-002-acceptance/hardening/HARDEN-002/runs/collection.stdout")
with tempfile.TemporaryDirectory(dir="hardening/HARDEN-003") as directory:
    tmp = Path(directory)
    results.W = tmp
    shutil.copyfile(inventory, tmp / "candidate-collection.stdout")
    for capture in (old / "runs").glob("acceptance.*"):
        shutil.copyfile(capture, tmp / capture.name)
    pristine = (tmp / "acceptance.stdout").read_bytes()
    def check():
        try:
            results.check_acceptance(True, tmp)
        except (ValueError, SystemExit) as exc:
            return f"rejected: {exc}"
        return "accepted"
    print("historical stream used only as a test fixture:", check())
    survivors = 0
    for label, before, after in (
        ("error before marker", b"Probe adapter tests passed.", b"ERROR: unexpected diagnostic\nProbe adapter tests passed."),
        ("contradictory aggregate", b"2826 passed, 9 skipped", b"1 failed, 2826 passed, 9 skipped"),
        ("false percentage", b"[100%]", b"[  1%]"),
    ):
        changed = pristine.replace(before, after)
        assert changed != pristine
        (tmp / "acceptance.stdout").write_bytes(changed)
        outcome = check()
        print(label, outcome)
        survivors += outcome == "accepted"
    print("unexpected acceptances:", survivors)
    raise SystemExit(int(survivors != 0))
PY
