"""Interrupt a synthetic 12,000-member job near completion and compare with a clean merge."""
import json, tempfile, time, zipfile
from pathlib import Path
from unittest.mock import patch
from contextlib import closing
import merge, resume

def trial(root):
    folder=root/"Source"
    folder.mkdir()
    with zipfile.ZipFile(folder/"takeout-001.zip","w",compression=8) as z:
        for i in range(12000):
            name=f"album{i//4000}/{i}.raw"
            z.writestr(name,(i%4000).to_bytes(4,'big')*1024)
            z.writestr(name+".json",json.dumps({"photoTakenTime":{"timestamp":"1700000000"}}))
    spec=dict(takeouts=[str(folder)],selections=[],parent=str(root),counts=[1],workers=3,embed_gps=False)
    db=root/"journal.sqlite"
    original=resume.Journal.put
    def stop(self,key,*args):
        if key.startswith("done:Library/0003501_"): raise OSError("simulated disconnection")
        return original(self,key,*args)
    with closing(resume.Journal(db)) as j:
        j.start(spec)
        with patch.object(resume.Journal,"put",stop):
            try: merge.continue_job(j,lambda:True)
            except OSError as e: assert str(e)=="simulated disconnection"
            else: raise AssertionError("failure did not fire")
    start=time.monotonic()
    with closing(resume.Journal(db)) as j,patch.object(merge,"repair",wraps=merge.repair) as mock:
        out=merge.continue_job(j,lambda:False)
        assert mock.call_count==500,mock.call_count
    elapsed=time.monotonic()-start
    clean=merge.merge_sources(confirm=lambda:True,**spec)
    assert (out/"Checksums.json").read_bytes()==(clean/"Checksums.json").read_bytes()
    assert len(list((out/"Library").iterdir()))==4000
    print(f"PASS 3500 reused, 500 rebuilt, checksum inventories identical in {elapsed:.2f}s of resumed work")

if __name__=="__main__":
    with tempfile.TemporaryDirectory(dir=Path(__file__).resolve().parent) as d: trial(Path(d))
