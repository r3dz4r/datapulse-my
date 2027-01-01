python3 -B - <<'PY'
import gzip
from pathlib import Path
import sys
import tempfile
root=Path("hardening/HARDEN-003")
sys.path.insert(0,str(root))
from validate_acceptance import RUNS, check_acceptance, validate_stdout
failed = RUNS / "acceptance-before.stdout"
original = failed.read_bytes() if failed.exists() else gzip.decompress(failed.with_suffix(".stdout.gz").read_bytes())
assert (RUNS/"acceptance-before.exit").read_bytes() == b"1\n"
with tempfile.TemporaryDirectory(dir=root) as tmp:
    dest=Path(tmp)
    for name in ("collection","shell","acceptance-before"):
        for part in ("start","end","exit","command","stdout","stderr"):
            path=RUNS/f"{name}.{part}"
            out=dest/(path.name.replace("acceptance-before.","acceptance."))
            out.write_bytes(original if path==failed else path.read_bytes())
    for label in ("actual failed capture","falsified zero exit","falsified zero exit and expected warning"):
        if label.startswith("falsified"):
            (dest/"acceptance.exit").write_bytes(b"0\n")
        if label.endswith("warning"):
            (dest/"acceptance.stderr").write_bytes((RUNS/"shell.stderr").read_bytes())
        try:
            check_acceptance(dest)
        except ValueError as err:
            print(label, "rejected:", err)
        else:
            raise AssertionError("accepted a red run")
PY
