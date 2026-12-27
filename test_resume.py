"""All I/O targets generated fixtures in the project, never user-selected volumes."""
import errno, hashlib, json, os, signal, sqlite3, subprocess, sys, tempfile, unittest, zipfile
from pathlib import Path
from contextlib import closing
from unittest.mock import patch
from types import SimpleNamespace
import merge, resume

class Restart(unittest.TestCase):
    def setUp(self):
        temp=tempfile.TemporaryDirectory(dir=Path(__file__).resolve().parent)
        self.addCleanup(temp.cleanup)
        self.root=Path(temp.name)
        self.source=self.root/"Old"
        self.out=self.root/"Destination"
        self.archive=self.root/"Account"
        for p in self.source,self.out,self.archive: p.mkdir()
        self.z=self.archive/"takeout-001.zip"
        jpg=self.source/"old.jpg"
        subprocess.run(["ffmpeg","-loglevel","error","-f","lavfi","-i","color=c=green:s=64x64","-frames:v","1",jpg],check=True)
        with zipfile.ZipFile(self.z,"w",compression=8) as z:
            z.writestr("a.jpg",jpg.read_bytes())
            z.writestr("a.jpg.json",json.dumps({"photoTakenTime":{"timestamp":"1700000000"},"geoData":{"latitude":12,"longitude":-32}}))
            z.writestr("unknown.dat",b"unknown")
        for n in range(5): (self.source/f"{n}.raw").write_bytes(bytes([n])*10000)
        self.spec=dict(takeouts=[str(self.archive)],selections=[str(self.source)],parent=str(self.out),
                       counts=[1],workers=1,embed_gps=True)
        self.state=self.root/"local"
        self.state.mkdir()
        self.db=self.state/"current.sqlite"
        self.original={p:merge.hashed(p) for p in [self.z,*self.source.iterdir()]}
    def start(self):
        with closing(resume.Journal(self.db)) as j:
            j.start(self.spec)
            self.work,self.target=j.folders()
    def again(self,confirm=None):
        with closing(resume.Journal(self.db)) as j:
            return merge.continue_job(j,confirm or (lambda:self.fail("asked for MERGE twice")))
    def stop(self):
        self.start()
        original=merge.repair
        def interrupt(exif,path,*args):
            if "0000004_" in path.name: raise KeyboardInterrupt()
            return original(exif,path,*args)
        with patch.object(merge,"repair",interrupt),self.assertRaises(KeyboardInterrupt):
            self.again(lambda:True)
        self.assertFalse(self.target.exists())
        self.assertEqual(len(list((self.work/"Library").iterdir())),3)
    def complete(self):
        out=self.again()
        self.assertEqual(out,self.target)
        self.assertFalse(self.work.exists())
        self.assertFalse((out/".nomedia").exists())
        self.assertFalse((out/".partial").exists())
        merge.verify(out)
        self.assertEqual(self.original,{p:merge.hashed(p) for p in self.original})
        return out
    def test_reuse_and_identical_result(self):
        self.stop()
        first=next((self.work/"Library").glob("0000001*"))
        stamp=first.stat().st_ino
        with patch.object(merge,"repair",wraps=merge.repair) as repair:
            out=self.complete()
            self.assertEqual(repair.call_count,3)
        self.assertEqual((out/"Library"/first.name).stat().st_ino,stamp)
        clean=merge.merge_sources(**self.spec,confirm=lambda:True)
        self.assertEqual((out/"Checksums.json").read_bytes(),(clean/"Checksums.json").read_bytes())
    def test_bad_finished_photo_and_missing_output(self):
        self.stop()
        first,second,*_=sorted((self.work/"Library").iterdir())
        first.write_bytes(b"tampered")
        second.unlink()
        (self.work/"Unclassified/0000001.bin").write_bytes(b"broken")
        with patch.object(merge,"repair",wraps=merge.repair) as repair:
            out=self.complete()
            self.assertEqual(repair.call_count,5)
        self.assertEqual((out/"Unclassified/0000001.bin").read_bytes(),b"unknown")
    def test_power_loss(self):
        self.spec["workers"]=3
        self.start()
        # Kill the process without flushing Python or running cleanup code.
        code="""import merge,resume,sys,os,signal
from pathlib import Path
j=resume.Journal(Path(sys.argv[1]))
orig=Path.replace
def stop(p,d):
    if d.parent.name=='Library' and d.name.startswith('0000003'):
        os.kill(os.getpid(),signal.SIGKILL)
    return orig(p,d)
Path.replace=stop
merge.continue_job(j,lambda: True)
"""
        result=subprocess.run([sys.executable,"-c",code,str(self.db)])
        self.assertEqual(result.returncode,-signal.SIGKILL)
        self.assertEqual(len(list((self.work/"Library").iterdir())),2)
        self.complete()
    def test_preapproval_scan(self):
        self.start()
        orig=resume.Journal.put
        def fail(j,key,*a,**kw):
            result=orig(j,key,*a,**kw)
            if key=="entry:4":
                j.flush()
                raise OSError(errno.EIO,"lost disk")
            return result
        with patch.object(resume.Journal,"put",fail),self.assertRaises(OSError): self.again(lambda:True)
        self.assertFalse(self.work.exists())
        with patch.object(merge,"digest",wraps=merge.digest) as counter:
            self.again(lambda:False)
            self.assertLess(counter.call_count,8)
        self.assertFalse(self.work.exists())
        self.again(lambda:True)
    def test_drive_gone_then_returned(self):
        self.stop()
        away=self.root/"away"
        self.out.rename(away)
        with self.assertRaises(OSError): self.again()
        self.assertFalse(self.out.exists())
        away.rename(self.out)
        self.complete()
    def test_wrong_drive(self):
        self.stop()
        self.out.rename(self.root/"away")
        self.work.mkdir(parents=True)
        (self.work/".nomedia").write_text("different")
        with self.assertRaisesRegex(ValueError,"marker"):self.again()
        self.assertFalse((self.work/"Library").exists())
    def test_input_changed(self):
        self.stop()
        p=self.source/"1.raw"
        p.write_bytes(b"changed")
        with self.assertRaisesRegex(ValueError,"Inputs changed"):self.again()
        self.assertFalse(self.target.exists())
    def test_change_same_size_and_mtime(self):
        self.stop()
        p=self.source/"0.raw"
        old=p.stat()
        p.write_bytes(b"x"*old.st_size)
        os.utime(p,ns=(old.st_atime_ns,old.st_mtime_ns))
        with self.assertRaisesRegex(ValueError,"changed"): self.again()
        self.assertFalse(self.target.exists())
    def test_zip_tampered(self):
        self.stop()
        old=self.z.stat()
        payload=self.z.read_bytes()
        self.z.write_bytes(b"xx"+payload[2:])
        os.utime(self.z,ns=(old.st_atime_ns,old.st_mtime_ns))
        with self.assertRaisesRegex(ValueError,"ZIP contents"):self.again()
    def test_reports_rebuilt(self):
        self.stop()
        for name in ("Inputs.json","Metadata.jsonl","Files.jsonl","Review.txt"):
            (self.work/name).write_bytes(b"truncated")
        self.complete()
    def test_bad_checkpoint(self):
        self.stop()
        with closing(sqlite3.connect(self.db)) as con:
            con.execute("update state set data='{}' where key like 'done:%'")
            con.commit()
        with self.assertRaisesRegex(ValueError,"Damaged checkpoint"):self.again()
        self.assertFalse(self.target.exists())
    def test_database_truncation(self):
        self.stop()
        self.db.write_bytes(b"bad database")
        with self.assertRaises(sqlite3.DatabaseError):self.again()
        self.assertFalse(self.target.exists())
    def test_report_link(self):
        self.stop()
        path=self.work/"Inputs.json"
        path.unlink()
        path.symlink_to(self.z)
        with self.assertRaisesRegex(ValueError,"Unexpected link"):self.again()
        self.assertEqual(merge.hashed(self.z),self.original[self.z])
    def test_output_link(self):
        self.stop()
        path=next((self.work/"Library").iterdir())
        path.unlink()
        path.symlink_to(self.z)
        with self.assertRaisesRegex(ValueError,"Unexpected link"):self.again()
        self.assertEqual(merge.hashed(self.z),self.original[self.z])
    def test_full_during_restart(self):
        self.stop()
        with patch("merge.shutil.disk_usage",return_value=SimpleNamespace(free=1)),self.assertRaisesRegex(ValueError,"space"):
            self.again()
        self.complete()
    def test_partial_file(self):
        self.start()
        original=merge.digest
        def gone(stream,out=None):
            if out and "Library-" in out.name:
                out.write(b"abc")
                raise OSError(errno.ENODEV,"drive disconnected")
            return original(stream,out)
        with patch.object(merge,"digest",gone),self.assertRaises(OSError):self.again(lambda:True)
        self.complete()
    def test_interrupted_final_verification(self):
        self.start()
        with patch.object(merge,"verify",side_effect=OSError(errno.EIO,"lost connection")),self.assertRaises(OSError):
            self.again(lambda:True)
        with patch.object(merge,"repair",side_effect=AssertionError("rebuilt a good file")):self.complete()
    def test_already_published(self):
        self.start()
        unlink=Path.unlink
        def interrupt(path,*a,**kw):
            if path==self.target/".nomedia":raise KeyboardInterrupt
            return unlink(path,*a,**kw)
        with patch.object(Path,"unlink",interrupt),self.assertRaises(KeyboardInterrupt):self.again(lambda:True)
        self.assertTrue((self.target/".nomedia").exists())
        self.complete()
        self.complete()
        self.assertEqual(len(list(self.out.iterdir())),1)
    def test_concurrent_launch(self):
        with resume.locked(self.state),self.assertRaisesRegex(ValueError,"already running"):
            with resume.locked(self.state):pass
    def test_launcher(self):
        self.stop()
        with patch.object(sys,"argv",["merge.py"]),patch("builtins.input",return_value="Q"):
            merge.launcher(self.state)
        self.assertTrue(self.db.exists())
        with patch.object(sys,"argv",["merge.py"]),patch("builtins.input",return_value=""):
            result=merge.launcher(self.state)
        self.assertEqual(result,self.target)
        self.assertFalse(self.db.exists())

    def test_incomplete_source(self):
        self.stop()
        with self.assertRaisesRegex(ValueError,"Unfinished merge"):
            merge.merge_sources([], [self.work],self.root,lambda:True)
    def test_start_fresh_after_damage(self):
        self.stop()
        self.db.write_bytes(b"broken")
        with patch.object(sys,"argv",["merge.py"]),patch("builtins.input",side_effect=["NEW","MERGE"]),patch("merge.new_spec",return_value=self.spec):
            fresh=merge.launcher(self.state)
        self.assertTrue(self.work.is_dir())
        self.assertTrue(fresh.is_dir())
        self.assertTrue(list(self.state.glob("current.sqlite.paused-*")))
    def test_fresh_keeps_old(self):
        self.stop()
        with patch.object(sys,"argv",["merge.py"]),patch("builtins.input",side_effect=["NEW","MERGE"]),patch("merge.new_spec",return_value=self.spec):
            fresh=merge.launcher(self.state)
        self.assertTrue(self.work.is_dir())
        self.assertNotEqual(fresh,self.target)
        self.assertFalse(self.db.exists())
    def test_surprise_stage_file(self):
        self.stop()
        path=self.work/".partial"/"Library-important.txt"
        path.write_bytes(b"mine")
        with self.assertRaisesRegex(ValueError,"staging"):self.again()
        self.assertEqual(path.read_bytes(),b"mine")
    def test_stale_candidate(self):
        self.stop()
        path=self.work/".partial"/"candidate.Library-0000001_x.jpg"
        path.write_bytes(b"broken")
        self.complete()
    def test_many_interruptions(self):
        self.stop()
        for _ in range(2):
            with patch.object(merge,"repair",side_effect=KeyboardInterrupt), self.assertRaises(KeyboardInterrupt):self.again()
        self.complete()
    def test_preview_cancel(self):
        with patch.object(sys,"argv",["merge.py"]),patch("builtins.input",return_value=""),patch("merge.new_spec",return_value=self.spec):
            merge.launcher(self.state)
        self.assertFalse(list(self.out.iterdir()))
        self.assertFalse(self.db.exists())
    def test_failure_at_rename(self):
        self.start()
        with patch.object(Path,"rename",side_effect=OSError(errno.ENODEV,"lost drive")),self.assertRaises(OSError):self.again(lambda:True)
        self.complete()
    def test_untracked(self):
        self.stop()
        path=self.work/"Library"/"0000004_2.raw"
        path.write_bytes(b"unexpected")
        with self.assertRaisesRegex(ValueError,"Untracked"):self.again()
        self.assertEqual(path.read_bytes(),b"unexpected")
    def test_no_lost_completed_file(self):
        self.stop()
        with patch.object(merge,"repair",side_effect=KeyboardInterrupt),self.assertRaises(KeyboardInterrupt):self.again()
        self.assertEqual(len(list((self.work/"Library").iterdir())),3)
        self.complete()

if __name__=="__main__": unittest.main()
