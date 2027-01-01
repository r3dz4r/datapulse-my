python3 -B - <<'PY'
from pathlib import Path
from tempfile import TemporaryDirectory
from scripts.tests.test_gen_okf_bundle import _generate, _files, _frontmatter, FIXTURE
import hashlib
with TemporaryDirectory(dir="hardening/HARDEN-003") as tmp:
    out = Path(tmp) / "okf"
    _generate(out)
    expected = FIXTURE / "expected"
    a, b = _files(expected), _files(out)
    assert a.keys() == b.keys()
    for name in sorted(a):
        if a[name] == b[name]:
            continue
        print("Changed", (expected / name).relative_to(Path.cwd()))
        revised = a[name]
        for entry in _frontmatter(expected / name)["sources"]:
            path = Path(entry["resource"])
            digest = "sha256:" + hashlib.sha256(path.read_bytes()).hexdigest()
            if entry["digest"] != digest:
                print(path, "pinned", entry["digest"], "computed", digest)
                revised = revised.replace(entry["digest"].encode(), digest.encode())
        print("Only source digests differ:", revised == b[name])
    print(sum(a[name]!=b[name] for name in a), "different files of", len(a))
    raise SystemExit(int(a != b))
PY
