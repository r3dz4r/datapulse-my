python3 - <<'PY'
from pathlib import Path
import gzip, hashlib, re
d = Path("hardening/HARDEN-003/runs")
for name in ["focused-before","focused-final-before","acceptance-before"]:
    path = d/(name+".stdout")
    dest = path.with_suffix(".stdout.gz")
    data = path.read_bytes()
    assert (d/(name+".exit")).read_bytes() == b"1\n"
    assert re.search(rb"[ \t]+$",data,re.M) or data.endswith(b"\n\n")
    compressed = gzip.compress(data, mtime=0)
    if not dest.exists():
        with dest.open("xb") as f:
            f.write(compressed)
    assert gzip.decompress(dest.read_bytes()) == data
    print(name,len(data), "original bytes, SHA-256", hashlib.sha256(data).hexdigest(),"gzip round trip verified")
    path.unlink()
PY
