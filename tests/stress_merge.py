"""Generated-only stress checks. All temporary files stay inside this project."""
import json, time, tempfile, zipfile, shutil, resource
from pathlib import Path
import merge

def stress(root,large):
    a=root/"A"; a.mkdir()
    count=1 if large else 12000
    with zipfile.ZipFile(a/"takeout-001.zip","w",compression=8,compresslevel=1) as z:
        if large:
            block=bytes(1024*1024)
            with z.open("big.raw","w",force_zip64=True) as stream:
                for n in range(4097): stream.write(block)
        else:
            for i in range(count):
                z.writestr(f'album{i//2000}/{i}.raw',(i%2000).to_bytes(4,'big')*64)
                z.writestr(f'album{i//2000}/{i}.raw.json',json.dumps({"photoTakenTime":{"timestamp":"1700000000"}}))
    start=time.monotonic()
    out=merge.merge_sources([a],[],root,lambda:True,(1,))
    rows=[json.loads(s) for s in (out/'Files.jsonl').read_text().splitlines()]
    assert sum(len(x['sources']) for x in rows)==count
    assert len(rows)==(1 if large else 2000)
    assert all(r['sha256']==r['output_sha256'] for r in rows)
    if large: assert (out/'Library'/rows[0]['file']).stat().st_size==4097*1024*1024
    print("PASS", count,"entries",round(time.monotonic()-start,2),"s, Python peak MiB",resource.getrusage(0).ru_maxrss/2**20)
if __name__=="__main__":
    for large in (True,False):
        with tempfile.TemporaryDirectory(dir=Path(__file__).resolve().parent) as d:
            if large and shutil.disk_usage(d).free<16*2**30:raise SystemExit("Need 16 GiB free")
            stress(Path(d),large)
