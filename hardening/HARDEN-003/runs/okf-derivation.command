set -eu
python3 -B - <<'PY'
from pathlib import Path
from tempfile import TemporaryDirectory
from scripts.tests.test_gen_okf_bundle import _generate, _files, _frontmatter, FIXTURE
from hashlib import sha256
import subprocess
with TemporaryDirectory(dir="hardening/HARDEN-003") as tmp:
    scratch = Path(tmp)
    cli = scratch / "quick"
    actual = scratch / "in-test"
    subprocess.run(["python3","scripts/gen_okf_bundle.py","--quick-test","--in",str(FIXTURE/"manifest.json"),
                    "--health",str(FIXTURE/"health.json"),"--changelog",str(FIXTURE/"changelog.json"),
                    "--out",str(cli)],check=True)
    _generate(actual)
    assert _files(actual)==_files(cli)
    print("Generator quick run and exact test rendering are byte-identical across", len(_files(cli)), "files.")
    for name in sorted((cli/"computations").glob("data-gov-my*.md")):
        sources = _frontmatter(name)["sources"]
        for item in sources:
            path = Path(item["resource"])
            assert item["digest"]=="sha256:" + sha256(path.read_bytes()).hexdigest()
        print(name.name, "matches all source files")
PY
git diff --exit-code HEAD -- scripts/tests/fixtures/okf/expected
git log -2 --format='%h %s' -- scripts/tests/fixtures/okf/expected/computations/data-gov-my.md
