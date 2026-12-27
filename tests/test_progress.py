"""Synthetic data only. Launchers run with a private copy of the project."""
import concurrent.futures, fcntl, io, os, pty, shutil, struct, subprocess
import tempfile, termios, time, unittest, zipfile
from pathlib import Path
import merge, transfer
from progress import Overall, Progress, advance, duration

class Terminal(io.StringIO):
    def isatty(self): return True

class Display(unittest.TestCase):
    def setUp(self):
        self.now=0
        self.out=Terminal()
        self.p=Progress("Merge",5,2_000_000_000,stream=self.out,clock=lambda:self.now)
        self.p.line()
    def test_rate_eta(self):
        self.p.add(500_000_000,1)
        self.now=2
        self.assertIn("25% 1/5 files  1.50 GB left  250.0 MB/s  ETA 6s",self.p.line())
    def test_stall_and_recovery(self):
        self.p.add(1_000_000)
        for n in range(1,10):
            self.now=n
            line=self.p.line()
        self.assertIn("0.0 MB/s  ETA --",line)
        self.now+=1
        self.p.add(600_000_000)
        self.assertIn("100.0 MB/s",self.p.line())
    def test_warmup(self):
        self.now=.99
        self.assertIn("-- MB/s  ETA --",self.p.line())
    def test_reuse(self):
        p=Progress("Merge",10,10000000000,done=9,credited=9000000000,stream=self.out,clock=lambda:self.now)
        self.assertIn("90% 9/10 files  1.00 GB left",p.line())
        self.now=2
        p.add(200000000)
        self.assertIn("100.0 MB/s  ETA 8s",p.line())
    def test_small_and_empty(self):
        p=Progress("Verify",2,0,stream=self.out)
        with p.track(0): pass
        self.assertIn("50%",p.line())
        self.p.add(self.p.size-1)
        self.assertIn("<0.01 GB left",self.p.line())
        with Progress("ZIP",0,0,stream=self.out): pass
        self.assertEqual(self.out.getvalue(),"")
    def test_install_pending(self):
        with self.p.track(self.p.size,finish=False): advance(self.p.size)
        self.assertIn("99% 0/5",self.p.line())
        self.p.add(files=5)
        self.assertIn("100%",self.p.line())
    def test_interrupted(self):
        with self.assertRaises(KeyboardInterrupt),self.p,self.p.track(500):
            advance(90)
            raise KeyboardInterrupt
        advance(80)
        self.assertEqual((self.p.used,self.p.done),(90,0))
        self.assertIn("Merge stopped",self.out.getvalue())
        self.assertFalse(self.p.thread.is_alive())
    def test_nested(self):
        with self.p.track(500):
            advance(10)
            with self.p.track(40): advance(500)
            advance(200)
            self.assertEqual(self.p.used,250)
        self.assertEqual((self.p.used,self.p.done),(540,2))
    def test_workers(self):
        def worker(_):
            with self.p.track(100):
                advance(30)
                advance(100)
        with concurrent.futures.ThreadPoolExecutor(6) as pool:
            list(pool.map(worker,range(500)))
        self.assertEqual((self.p.used,self.p.done),(50000,500))
    def test_log(self):
        out=io.StringIO()
        with Progress("Merge",1,30,stream=out) as p,p.track(30): advance(30)
        self.assertIsNone(p.thread)
        self.assertEqual(out.getvalue(),"")
    def test_broken_terminal(self):
        with self.p:
            self.out.close()
            self.p.draw()
        self.assertFalse(Progress("ZIP",1,1,stream=self.out).live)
    def test_layout(self):
        for width in range(1,150): self.assertLessEqual(len(self.p.line(width)),width)
        for s in ("[","files","GB left","MB/s","ETA"): self.assertIn(s,self.p.line(79))
        self.assertEqual([duration(n) for n in (0.1,59.5,3599,3601)],["1s","1m00s","59m59s","1h00m"])
    def test_live_large_file(self):
        with self.p:
            with self.p.track(5_000_000):
                merge.digest(io.BytesIO(bytes(2_000_000)))
                self.assertEqual(self.p.used,2_000_000)
                limit=time.monotonic()+3
                while self.out.getvalue().count("\r")<2 and time.monotonic()<limit:
                    time.sleep(.02)
                self.assertGreaterEqual(self.out.getvalue().count("\r"),2)
        self.assertEqual(self.out.getvalue().count("\n"),1)
    def test_partial_reuse_and_write(self):
        from local_inputs import Local,signature
        with tempfile.TemporaryDirectory(dir=Path(__file__).resolve().parent) as tmp:
            src=Path(tmp)/"video.raw"
            stage=Path(tmp)/"stage"
            data=b"x"*(transfer.BLOCK*3+40)
            src.write_bytes(data)
            stage.write_bytes(data[:-1700])
            sha,marks,_=transfer.fingerprint(io.BytesIO(data),len(data),{})
            item=merge.Item(None,Local(src,src.name,signature(src.stat())),"local",sha,"raw",prefixes=marks)
            with self.p.track(len(data),finish=False):
                self.assertEqual(transfer.resume_copy(item,stage),1700)
                self.assertEqual((self.p.used,self.p.done),(len(data),0))
            self.assertEqual(stage.read_bytes(),data)
    def test_fingerprint(self):
        with self.p.track(10_000_000):
            transfer.fingerprint(io.BytesIO(bytes(3000000)),3000000,{})
            self.assertEqual(self.p.used,3000000)

class OverallDisplay(unittest.TestCase):
    def setUp(self):
        self.out=Terminal()
        self.job=Overall(100,stream=self.out)
        self.now=0
    def phase(self,name,size=100,**kwargs):
        return Progress(name,1,size,clock=lambda:self.now,overall=self.job,**kwargs)
    def finish(self,name,size=100,**kwargs):
        with self.phase(name,size,**kwargs) as bar:
            self.now+=10
            bar.add(size-bar.credit,1)
    def row(self):
        return self.out.getvalue().split("Overall")[-1].splitlines()[0]
    def test_both_verifications(self):
        self.finish("Scan folder")
        self.assertIn("25%  ETA 30s",self.row())
        self.job.plan(100)
        self.finish("Merge")
        self.assertIn("50%  ETA 20s",self.row())
        self.finish("Verify")
        self.assertIn("75%  ETA 10s",self.row())
        self.finish("Originals")
        self.assertIn("99%",self.row())
        self.job.complete()
        self.assertIn("100%  ETA 0s",self.row())
    def test_preview_wait(self):
        self.finish("Scan folder")
        self.now+=9000
        with self.phase("Merge") as bar:
            self.assertIn("ETA 30s",self.row())
            self.now+=5
            bar.add(50)
            bar.draw()
            self.assertIn("37%  ETA 25s",self.row())
    def test_adjust_after_dedupe(self):
        self.finish("Scan folder")
        self.job.plan(50)
        self.finish("Merge",50)
        self.assertIn("50%",self.row())
        self.finish("Verify",60,estimate=50)
        self.assertEqual(self.job.total-self.job.finished,100)
    def test_compressed(self):
        self.finish("Scan ZIP",10000,estimate=100)
        self.assertIn("33%",self.row())
        self.job.plan(10000)
        self.assertEqual(self.job.total,30100)
    def test_resume(self):
        self.finish("Scan folder")
        self.job.plan(100,True)
        self.finish("Recovery")
        self.finish("Merge",credited=90)
        self.assertEqual(self.job.measured,210)
        self.assertEqual(self.job.total-self.job.finished,200)
    def test_stall(self):
        with self.phase("Scan folder") as bar:
            self.now+=2
            bar.add(10)
            bar.draw()
            self.now+=10
            bar.draw()
            self.assertIn("ETA --",self.row())
    def test_failed_verification(self):
        self.finish("Scan folder")
        self.finish("Merge")
        with self.assertRaises(OSError),self.phase("Verify") as bar:
            bar.add(99)
            raise OSError("connection lost")
        self.assertIn("ETA --",self.row())
        self.assertNotIn("100%  ETA",self.out.getvalue())
        self.assertEqual(self.job.finished,200)
    def test_silent(self):
        self.job.stream=io.StringIO()
        self.finish("Scan folder")
        self.job.complete()
        self.assertEqual(self.job.stream.getvalue(),"")
    def test_width(self):
        for width in range(1,120):
            self.assertLessEqual(len(self.job.format(width,90,"10h25m")),width)

class Launchers(unittest.TestCase):
    def test_terminal_merge_and_verify(self):
        project=Path(__file__).resolve().parents[1]
        with tempfile.TemporaryDirectory(dir=project) as tmp:
            root=Path(tmp)
            for name in ("engine/merge.py","engine/progress.py","engine/local_inputs.py","engine/resume.py","engine/transfer.py","scripts/Merge Takeouts.command","scripts/Verify Merge.command"):
                dst = root / name if name.startswith("engine/") else root / Path(name).name
                dst.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(project/name, dst)
            def run(*args,reply=b"",code=0):
                master,slave=pty.openpty()
                try:
                    fcntl.ioctl(slave,termios.TIOCSWINSZ,struct.pack("HHHH",24,104,0,0))
                    import select, threading
                    done=threading.Event()
                    def drain():
                        data=bytearray()
                        while True:
                            if select.select([master],[],[],.05)[0]:
                                data.extend(os.read(master,8192))
                            elif done.is_set(): return data
                    with concurrent.futures.ThreadPoolExecutor(1) as pool:
                        reader=pool.submit(drain)
                        try:
                            result=subprocess.run(args,cwd=root,input=reply,stdout=subprocess.PIPE,stderr=slave,timeout=25)
                        finally:
                            done.set()
                        data=reader.result()
                    self.assertEqual(result.returncode,code,(result.stdout,data))
                    return data.decode()
                finally:
                    os.close(slave)
                    os.close(master)
            for d in ("old","takeout","out"): (root/d).mkdir()
            (root/"old"/"one.raw").write_bytes(b"first")
            (root/"old"/"unknown.xyz").write_bytes(b"other")
            with zipfile.ZipFile(root/"takeout"/"part-001.zip","w") as z:
                z.writestr("folder/one.raw",b"first")
                z.writestr("folder/two.raw",bytes(2000001))
            text=run("./Merge Takeouts.command","--takeout","takeout","--add","old","--out","out",reply=b"1\n\nMERGE\n")
            for label in ("Scan ZIP","Scan folder","Merge","Verify","Originals"):
                self.assertIn(label+" done",text)
            self.assertIn("100% 3/3 files",text)
            self.assertIn("Overall",text)
            self.assertIn("\033[1A",text)
            self.assertEqual(text.count("100%  ETA 0s"),1)
            self.assertLess(text.index("Originals done"),text.index("100%  ETA 0s"))
            folder=next((root/"out").glob("Merged-*"))
            standalone=run("./Verify Merge.command",folder)
            self.assertIn("100% 8/8 files",standalone)
            self.assertNotIn("Overall",standalone)
            next((folder/"Library").iterdir()).write_bytes(b"corruption")
            text=run("./Verify Merge.command",folder,code=1)
            self.assertIn("Verify stopped",text)
            self.assertNotIn("Verify done",text)
