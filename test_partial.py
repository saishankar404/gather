"""Synthetic byte-level restart cases. All temporary data stays inside this project."""
from pathlib import Path
from contextlib import closing
from unittest.mock import patch
import io, hashlib, os, signal, subprocess, sys, tempfile, unittest, zipfile, random, json
import transfer, merge, resume
from local_inputs import Local,signature

class Copy(unittest.TestCase):
    def setUp(self):
        temp=tempfile.TemporaryDirectory(dir=Path(__file__).resolve().parent)
        self.addCleanup(temp.cleanup)
        self.root=Path(temp.name)
        self.stage=self.root/'partial'
        self.src=self.root/'source.raw'
        self.block=4096
        block=patch.object(transfer,'BLOCK',self.block)
        block.start()
        self.addCleanup(block.stop)
        self.data=random.Random(99).randbytes(6*self.block+137)
        self.src.write_bytes(self.data)
        self.original=hashlib.sha256(self.data).hexdigest()
        self.marks=transfer.fingerprint(io.BytesIO(self.data),len(self.data),{})[1]
        self.item=merge.Item(None,Local(self.src,'source.raw',signature(self.src.stat())),'local',self.original,'raw',prefixes=self.marks)
    def zitem(self,compression):
        p=self.root/'data.zip'
        with zipfile.ZipFile(p,'w',compression=compression) as z:
            z.writestr('dir/',b'')
            z.writestr('dir/映画.raw',self.data)
            z.writestr('after',b'more')
        z=zipfile.ZipFile(p)
        self.addCleanup(z.close)
        return merge.Item(z,z.infolist()[1],'zip',self.original,'raw',prefixes=self.marks)
    def check_resume(self,item,saved):
        self.stage.write_bytes(saved)
        offsets=[]
        write=transfer.write_all
        def record(out,data):
            offsets.append((out.tell(),len(data)))
            write(out,data)
        with patch.object(transfer,"write_all",record):
            written=transfer.resume_copy(item,self.stage)
        self.assertEqual(written,sum(n for _,n in offsets))
        self.assertEqual(self.stage.read_bytes(),self.data)
        self.assertEqual(self.src.read_bytes(),self.data)
        return offsets
    def offsets(self,item):
        for n in (0,1,4095,4096,4097,8193,len(self.data)-1,len(self.data)):
            with self.subTest(n=n):
                offsets=self.check_resume(item,self.data[:n])
                if n==len(self.data): self.assertFalse(offsets)
                else:
                    self.assertEqual(offsets[0][0],n)
                    self.assertEqual(sum(v for _,v in offsets),len(self.data)-n)
    def test_local_offsets(self): self.offsets(self.item)
    def test_stored_offsets(self): self.offsets(self.zitem(0))
    def test_deflate_offsets(self): self.offsets(self.zitem(8))
    def test_no_marks_legacy(self):
        self.item.prefixes=[]
        self.offsets(self.item)
    def test_random_offsets(self):
        rand=random.Random(123)
        for _ in range(64):
            n=rand.randrange(len(self.data))
            self.assertEqual(self.check_resume(self.item,self.data[:n])[0][0],n)
    def test_overlong_tail(self):
        self.assertFalse(self.check_resume(self.item,self.data+b'garbage'))
    def test_corrupt_middle(self):
        saved=bytearray(self.data)
        saved[4097]^=1
        self.assertEqual(self.check_resume(self.item,saved),[(4097,4095)])
    def test_deflate_damage(self):
        saved=bytearray(self.data[:-1])
        saved[4101]^=1
        self.assertEqual(self.check_resume(self.zitem(8),saved),[(4101,4091),(len(self.data)-1,1)])
    def test_corrupt_prefix(self):
        saved=bytearray(self.data[:15000])
        saved[1]^=1
        saved[-1]^=1
        self.assertEqual(self.check_resume(self.item,saved)[0][0],1)
    def test_short_write(self):
        class Partial(io.BytesIO):
            def write(self,b):return super().write(b[:11])
        buf=Partial()
        transfer.write_all(buf,self.data)
        self.assertEqual(buf.getvalue(),self.data)
    def test_zero_write(self):
        class NoWrite(io.BytesIO):
            def write(self,b):return 0
        with self.assertRaisesRegex(ValueError,'Short write'):transfer.write_all(NoWrite(),self.data)
    def test_source_changed(self):
        self.src.write_bytes(b'bad')
        self.stage.write_bytes(self.data[:700])
        with self.assertRaisesRegex(ValueError,'Source changed'):transfer.resume_copy(self.item,self.stage)
    def test_bad_hash(self):
        self.item.sha='bad'
        with self.assertRaisesRegex(ValueError,'differs'):transfer.resume_copy(self.item,self.stage)
    def test_bad_mark(self):
        self.item.prefixes[0]='broken'
        with self.assertRaisesRegex(ValueError,'differs'):transfer.resume_copy(self.item,self.stage)
    def test_hardlink(self):
        os.link(self.src,self.stage)
        with self.assertRaises(ValueError):transfer.resume_copy(self.item,self.stage)
        self.assertEqual(self.src.read_bytes(),self.data)
    def test_symlink(self):
        self.stage.symlink_to(self.src)
        with self.assertRaises(OSError):transfer.resume_copy(self.item,self.stage)
    def test_sync_error(self):
        with patch.object(transfer,"SYNC",100),patch.object(os,"fsync",side_effect=OSError('disconnected')),self.assertRaises(OSError):
            transfer.resume_copy(self.item,self.stage)
        self.assertEqual(self.stage.stat().st_size,self.block)
        self.assertEqual(transfer.resume_copy(self.item,self.stage),len(self.data)-self.block)
    def test_stored_pread_range(self):
        item=self.zitem(0)
        with patch("os.pread",wraps=os.pread) as pread:
            self.check_resume(item,self.data[:5*self.block])
            self.assertEqual(sum(c.args[1] for c in pread.call_args_list),len(self.data)-5*self.block)
    def test_zip_hash_with_gaps(self):
        self.zitem(8)
        path=self.root/'data.zip'
        with path.open('rb') as f:
            reader=transfer.ArchiveReader(f)
            reader.scanning=True
            for offset,n in [(501,10),(50,100),(0,1000),(5000,1000)]:
                reader.seek(offset)
                reader.read(n)
            self.assertEqual(reader.finish(),merge.hashed(path))
    def test_zip_short(self):
        with self.src.open('rb') as f:
            reader=transfer.ArchiveReader(f)
            self.src.write_bytes(b'')
            with self.assertRaisesRegex(ValueError,'truncated'):reader.finish()
    def test_same_prefix_different_tail(self):
        data=self.data[:-1]+bytes([self.data[-1]^1])
        digest,_,compared=transfer.fingerprint(io.BytesIO(data),len(data),{(len(data),self.marks[0]):self.item})
        self.assertIsNone(compared)
        self.assertNotEqual(digest,self.original)
    def test_short_input(self):
        with self.assertRaisesRegex(ValueError,'Short read'):transfer.fingerprint(io.BytesIO(b'a'),100,{})
    def test_crash_mid_write(self):
        # Kill a real process while writing into an already partially copied file.
        self.stage.write_bytes(self.data[:100])
        code="""import os,signal,sys,merge,transfer,io
from local_inputs import Local,signature
from pathlib import Path
p,d=map(Path,sys.argv[1:])
transfer.BLOCK=4096
with p.open('rb') as stream:h,m,_=transfer.fingerprint(stream,p.stat().st_size,{})
item=merge.Item(None,Local(p,p.name,signature(p.stat())),'local',h,'raw',prefixes=m)
def kill(f,data):
    f.write(data[:263])
    os.kill(os.getpid(),signal.SIGKILL)
transfer.write_all=kill
transfer.resume_copy(item,d)
"""
        r=subprocess.run([sys.executable,"-c",code,self.src,self.stage])
        self.assertEqual(r.returncode,-signal.SIGKILL)
        self.assertEqual(self.stage.stat().st_size,363)
        self.assertEqual(transfer.resume_copy(self.item,self.stage),len(self.data)-363)
        self.assertEqual(self.stage.read_bytes(),self.data)
    def full_zip(self,kind):
        folder=self.root/'Account';folder.mkdir()
        path=folder/'takeout-001.zip'
        with zipfile.ZipFile(path,'w',compression=kind) as z:
            z.writestr('album/',b'')
            z.writestr('album/one.raw',self.data)
            z.writestr('album/two.raw',self.data)
            z.writestr('album/three.raw',self.data[:-1]+b'x')
            z.writestr('album/special.zzz',self.data)
            z.comment=b'archive metadata'
        spec=dict(takeouts=[str(folder)],selections=[],parent=str(self.root),counts=[1],workers=1,embed_gps=False)
        db=self.root/'job'
        real=merge.digest
        def partial(stream,out=None):
            if out and 'Library-' in out.name:
                out.write(stream.read(16385))
                raise KeyboardInterrupt()
            return real(stream,out)
        with closing(resume.Journal(db)) as j:
            j.start(spec)
            with patch('merge.digest',partial),self.assertRaises(KeyboardInterrupt):
                merge.continue_job(j,lambda:True)
        with closing(resume.Journal(db)) as j,patch('transfer.write_all',wraps=transfer.write_all) as w:
            out=merge.continue_job(j,lambda:False)
            self.assertEqual(sum(len(c.args[1]) for c in w.call_args_list),len(self.data)-16385)
        clean=merge.merge_sources(**spec,confirm=lambda:True)
        self.assertEqual((out/'Checksums.json').read_bytes(),(clean/'Checksums.json').read_bytes())
        self.assertEqual(len(list((out/'Library').iterdir())),2)
        self.assertEqual(json.loads((out/'Inputs.json').read_text())[0]['sha256'],merge.hashed(path))
    def test_full_stored(self): self.full_zip(0)
    def test_full_compressed(self):self.full_zip(8)

    def test_interrupted_video_with_metadata(self):
        folder=self.root/"Backup"
        folder.mkdir()
        movie=folder/"test.mp4"
        subprocess.run(["ffmpeg","-loglevel","error","-f","lavfi","-i","testsrc2=size=384x256:rate=24",
            "-f","lavfi","-i","anullsrc","-t","1","-c:a","aac",movie],check=True)
        original=merge.hashed(movie)
        (folder/"test.mp4.json").write_text(json.dumps(dict(title=movie.name,photoTakenTime={"timestamp":"1700000000"})))
        spec=dict(takeouts=[],selections=[str(folder)],parent=str(self.root),counts=[],workers=1,embed_gps=False)
        db=self.root/"journal"
        count=movie.stat().st_size*9//10
        real=merge.digest
        def interrupt(f,out=None):
            if out and 'Library-' in out.name:
                out.write(f.read(count))
                raise OSError('disconnect')
            return real(f,out)
        with closing(resume.Journal(db)) as j:
            j.start(spec)
            with patch.object(merge,'digest',interrupt),self.assertRaises(OSError):
                merge.continue_job(j,lambda:True)
        with closing(resume.Journal(db)) as j,patch('transfer.write_all',wraps=transfer.write_all) as writes:
            resumed=merge.continue_job(j,lambda:False)
        self.assertEqual(sum(len(c.args[1]) for c in writes.call_args_list),movie.stat().st_size-count)
        clean=merge.merge_sources(**spec,confirm=lambda:True)
        self.assertEqual((resumed/"Checksums.json").read_bytes(),(clean/"Checksums.json").read_bytes())
        self.assertEqual(json.loads((resumed/"Files.jsonl").read_text())["changes"],["UTC date"])
        self.assertEqual(merge.hashed(movie),original)
    def test_in_scan_duplicate_compare(self):
        old=self.item
        sha,marks,compared=transfer.fingerprint(io.BytesIO(self.data),len(self.data),{(len(self.data),self.marks[0]):old})
        self.assertIs(compared,old)
        self.assertEqual((sha,marks),(self.original,self.marks))
    def test_two_stops(self):
        self.stage.write_bytes(self.data[:123])
        def stop(f,data):
            f.write(data[:111])
            raise OSError("disk full")
        for n in range(2):
            with patch.object(transfer,"write_all",stop),self.assertRaises(OSError):
                transfer.resume_copy(self.item,self.stage)
        self.assertEqual(transfer.resume_copy(self.item,self.stage),len(self.data)-345)
        self.assertEqual(self.stage.read_bytes(),self.data)
    def test_recovery_when_only_remaining_space_available(self):
        from types import SimpleNamespace
        db=self.root/"journal"
        with closing(resume.Journal(db)) as j:
            spec=dict(takeouts=[],selections=[str(self.src)],parent=str(self.root),counts=[],workers=1,embed_gps=False)
            j.start(spec)
            real=merge.digest
            def interrupt(f,out=None):
                if out:
                    out.write(f.read(len(self.data)-1))
                    raise KeyboardInterrupt()
                return real(f,out)
            with patch.object(merge,'digest',interrupt),self.assertRaises(KeyboardInterrupt):merge.continue_job(j,lambda:True)
        with closing(resume.Journal(db)) as j,patch('merge.shutil.disk_usage',return_value=SimpleNamespace(free=100*merge.CHUNK+2049)):
            out=merge.continue_job(j,lambda:False)
            self.assertEqual(next((out/'Library').iterdir()).read_bytes(),self.data)
    def test_interrupted_scan_zip_binding(self):
        archive=self.root/"Archive";archive.mkdir()
        for n in (1,2):
            with zipfile.ZipFile(archive/f"takeout-{n:03d}.zip","w") as z:
                z.writestr(f"sample{n}.raw",self.data+bytes([n]))
        db=self.root/"journal"
        spec=dict(takeouts=[str(archive)],selections=[],parent=str(self.root),counts=[2],workers=1,embed_gps=False)
        with closing(resume.Journal(db)) as j:
            j.start(spec)
            orig=j.bind
            def stop(k,d):
                orig(k,d)
                if k=="archive:0":raise KeyboardInterrupt()
            with patch.object(j,"bind",stop),self.assertRaises(KeyboardInterrupt):merge.continue_job(j,lambda:True)
        with closing(resume.Journal(db)) as j,patch.object(transfer,'fingerprint',wraps=transfer.fingerprint) as f:
            out=merge.continue_job(j,lambda:True)
            self.assertEqual(f.call_count,1)
            self.assertEqual(len(list((out/"Library").iterdir())),2)

    def test_fresh_flush_failure_and_resume(self):
        with self.stage.open('wb') as dest,patch.object(transfer,'SYNC',100),patch('os.fsync',side_effect=OSError('lost drive')):
            with self.assertRaises(OSError):merge.digest(io.BytesIO(self.data),dest)
        self.assertEqual(transfer.resume_copy(self.item,self.stage),0)
        self.assertEqual(self.stage.read_bytes(),self.data)
    def test_fresh_short_write(self):
        class Partial(io.BytesIO):
            def write(self,b): return len(b)-1
        with self.assertRaisesRegex(ValueError,'Short write'):
            merge.digest(io.BytesIO(self.data),Partial())
    def test_many_identical_headers(self):
        folder=self.root/'inputs'
        folder.mkdir()
        for n in range(8):
            (folder/f"{n}.raw").write_bytes(self.data+bytes([n%2]))
        with patch.object(merge,'same',wraps=merge.same) as compare:
            out=merge.merge_sources([],[folder],self.root,lambda:True)
        self.assertEqual(compare.call_count,6)
        self.assertEqual({p.read_bytes() for p in (out/'Library').iterdir()},{self.data+b'\x00',self.data+b'\x01'})
if __name__=='__main__':unittest.main()
