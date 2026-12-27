"""Large logical-volume correctness test. Synthetic sparse files, no SSD benchmarking."""
import tempfile,time,resource,shutil,json
from pathlib import Path
import merge
with tempfile.TemporaryDirectory(dir=Path(__file__).resolve().parent) as name:
    root=Path(name)
    folder=root/'fake';folder.mkdir()
    if shutil.disk_usage(root).free < 14*2**30: raise SystemExit("Insufficient headroom")
    for n in range(100):
        path=folder/f"sample-{n}.raw"
        with path.open("xb") as f:
            f.seek(2**30-1)
            f.write(bytes([n%2]))
        if path.stat().st_blocks*512>2**20:raise SystemExit("No sparse file support")
    start=time.monotonic()
    out=merge.merge_sources([],[folder],root,lambda:True)
    rows=list(map(json.loads,(out/'Files.jsonl').read_text().splitlines()))
    assert len(rows)==2 and all(len(r["sources"])==50 and r["sha256"]==r["output_sha256"] for r in rows)
    print("PASS 100 GiB logical size, 2 GiB output, seconds",round(time.monotonic()-start,2),"Python peak MiB",resource.getrusage(0).ru_maxrss/2**20)
