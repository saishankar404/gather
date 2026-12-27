"""10 GiB logical stream on a sparse internal test file. Write just the last GiB."""
import tempfile, shutil, time, os, resource
from contextlib import closing
from pathlib import Path
from unittest.mock import patch
import merge,transfer,resume

GiB=1<<30
def trial(root):
    if shutil.disk_usage(root).free<14*GiB: raise SystemExit("Need 14 GiB free")
    src=root/"synthetic.raw"
    with src.open("xb") as f:
        for i in range(10):
            f.seek((i+1)*GiB-1)
            f.write(bytes([i+1]))
    assert src.stat().st_blocks*512<GiB
    db=root/"local.sqlite"
    spec=dict(takeouts=[],selections=[str(src)],parent=str(root),counts=[],workers=1,embed_gps=False)
    real=merge.digest
    def interrupt(stream,out=None):
        if out:
            # Preserve sparse holes while placing the same prefix as an interrupted copy.
            for i in range(9):
                out.seek((i+1)*GiB-1)
                out.write(bytes([i+1]))
            raise KeyboardInterrupt()
        return real(stream)
    with closing(resume.Journal(db)) as j:
        j.start(spec)
        with patch.object(merge,'digest',interrupt):
            try: merge.continue_job(j,lambda:True)
            except KeyboardInterrupt: pass
            else: raise AssertionError("interruption failed")
        stage=next((j.folders()[0]/'.partial').iterdir())
        assert stage.stat().st_size==9*GiB
    writes=[]
    original=transfer.write_all
    def record(f,data):
        writes.append((f.tell(),len(data)))
        original(f,data)
    start=time.monotonic()
    with closing(resume.Journal(db)) as j,patch.object(transfer,'write_all',record):
        result=merge.continue_job(j,lambda:False)
    elapsed=time.monotonic()-start
    assert writes[0][0]==9*GiB and sum(n for off,n in writes)==GiB
    assert all(off>=9*GiB for off,n in writes)
    assert next((result/'Library').iterdir()).stat().st_size==10*GiB
    print('PASS first write',writes[0][0],'bytes written',sum(n for off,n in writes),
          'resume seconds',round(elapsed,2),'Python peak MiB',round(resource.getrusage(0).ru_maxrss/2**20,1))

if __name__=='__main__':
    with tempfile.TemporaryDirectory(dir=Path(__file__).resolve().parent) as d:trial(Path(d))
