python3 -B - <<'PY'
from pathlib import Path
import gzip,re
from collections import Counter
r=Path("hardening/HARDEN-003/runs")
nodes=(r/"collection.stdout").read_bytes().split(b"\n\n")[0].splitlines()
def stream(name):
    source=r/(name+".stdout")
    return source.read_bytes() if source.exists() else gzip.decompress(source.with_suffix(".stdout.gz").read_bytes())
def marks(name):
    assert (r/(name+".exit")).read_bytes()==b"1\n"
    out=stream(name)
    result=b""
    for line in out.splitlines():
        m=re.fullmatch(rb"([.FsE]+) +\[([ 0-9]{3})%\]",line)
        if not m: break
        result+=m.group(1)
        assert int(m.group(2))==len(result)*100//len(nodes)
    assert len(result)==len(nodes)==1319
    counts=Counter(result.decode())
    print(name, dict(counts), out.splitlines()[-1].decode())
    assert f"{counts['F']} failed, {counts['.']} passed in ".encode() in out.splitlines()[-1]
    return result
assert (r/"acceptance-before.command").read_bytes()==(r/"acceptance.command").read_bytes()
before=marks("acceptance-before")
after=marks("acceptance")
for node,old,new in zip(nodes,before,after,strict=True):
    if old!=new: print(chr(old), "->", chr(new),node.decode())
assert before.count(b"F")==14
assert all(b==ord(".") for a,b in zip(before,after) if a==ord("F"))
assert [n for n,v in zip(nodes,after) if v!=ord(".")]==[b"scripts/tests/test_gen_okf_bundle.py::test_matches_golden_fixture"]
print("All 14 original failures cleared. Full acceptance still fails on the OKF fixture.")
PY
