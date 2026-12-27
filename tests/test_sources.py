import json, os, subprocess, tempfile, unittest, zipfile
from unittest.mock import patch
from pathlib import Path
import merge

class Sources(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory(dir=Path(__file__).resolve().parent)
        self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name)
        self.old=self.root/"Old";self.old.mkdir()
        self.photo=self.old/"a.jpg"
        subprocess.run(["ffmpeg","-loglevel","error","-f","lavfi","-i","color=c=red:s=64x64","-frames:v","1",self.photo],check=True)
        self.pic=self.photo.read_bytes()
        self.meta={"title":"a.jpg","photoTakenTime":{"timestamp":"1700000000"}}
    def archive(self,n,data):
        p=self.root/str(n);p.mkdir()
        with zipfile.ZipFile(p/"takeout-001.zip","w",compression=8) as z:
            for path,contents in data.items():z.writestr(path,contents)
        return p
    def build(self,inputs=None,zips=(),workers=3,confirm=lambda:True):
        return merge.merge_sources(zips,inputs if inputs is not None else [self.old],self.root,confirm,[1]*len(zips),False,workers)
    def rows(self,out,name="Files"):
        return [json.loads(line) for line in (out/(name+".jsonl")).read_text().splitlines()]
    def test_all_three(self):
        a=self.archive(1,{"a.jpg":self.pic,"a.jpg.json":json.dumps(self.meta)})
        b=self.archive(2,{"fromB.jpg":self.pic})
        sub=self.old/"2019";sub.mkdir()
        (sub/"a.jpg").write_bytes(self.pic+b"other")
        out=self.build(zips=[a,b])
        rows=self.rows(out)
        self.assertEqual(len(rows),2)
        self.assertEqual(len(rows[0]["sources"]),3)
        self.assertEqual(rows[0]["changes"],["UTC date"])
        self.assertEqual(len(self.rows(out,"Metadata")),1)
        self.assertEqual(self.photo.read_bytes(),self.pic)
    def test_multiple_takeouts(self):
        zips=[self.archive(i,{f"{i}.jpg":self.pic}) for i in range(5)]
        self.assertEqual(len(self.rows(self.build([],zips))[0]["sources"]),5)
    def test_multiple_folders(self):
        roots=[self.old]
        for n in range(15):
            p=self.root/str(n);p.mkdir()
            (p/"a.jpg").write_bytes(self.pic)
            roots.append(p)
        self.assertEqual(len(self.rows(self.build(roots))[0]["sources"]),16)
    def test_overlap(self):
        sub=self.old/"sub";sub.mkdir()
        photo=sub/"nested.jpg";photo.write_bytes(self.pic)
        rows=self.rows(self.build([self.old,self.old,sub,photo,self.photo]))
        self.assertEqual(len(rows[0]["sources"]),2)
    def test_selection(self):
        (self.old/"ignore.jpg").write_bytes(b"bad")
        self.assertEqual(len(self.rows(self.build([self.photo]))),1)
    def test_no_sources(self):
        with self.assertRaisesRegex(ValueError,"at least one"):self.build([])
    def test_unknown(self):
        (self.old/'odd').write_bytes(b"odd")
        (self.old/'._actual.jpg').write_bytes(self.pic)
        (self.old/'.DS_Store').touch()
        out=self.build()
        self.assertEqual(len(self.rows(out)[0]["sources"]),2)
        self.assertEqual((out/'Unclassified/0000001.bin').read_bytes(),b"odd")
    def test_local_sidecar(self):
        meta=self.old/"a.jpg.json"
        meta.write_text(json.dumps(self.meta))
        rows=self.rows(self.build([meta,self.photo]))
        self.assertEqual(rows[0]["changes"],["UTC date"])
    def test_conflicting_local(self):
        a=self.archive(1,{"a.jpg":self.pic,"a.jpg.json":json.dumps(self.meta)})
        self.meta['photoTakenTime']['timestamp']="1600000000"
        (self.old/"a.jpg.json").write_text(json.dumps(self.meta))
        row=self.rows(self.build(zips=[a]))[0]
        self.assertIn("date conflict",row["review"])
        self.assertEqual(row["sha256"],row["output_sha256"])
    def test_different_paths(self):
        sub=self.old/"sub";sub.mkdir()
        (sub/"a.jpg.json").write_text(json.dumps(self.meta))
        out=self.build()
        self.assertFalse(self.rows(out)[0]['changes'])
        self.assertIn("unmatched",self.rows(out,"Metadata")[0]["status"])
    def test_local_wrong_title(self):
        self.meta["title"]="different.jpg"
        (self.old/"a.jpg.json").write_text(json.dumps(self.meta))
        self.assertFalse(self.rows(self.build())[0]["changes"])
    def test_hardlink(self):
        os.link(self.photo,self.old/"copy.jpg")
        self.assertEqual(len(self.rows(self.build())[0]["sources"]),2)
    def test_link(self):
        (self.old/"loop").symlink_to(self.old)
        with self.assertRaisesRegex(ValueError,"Link"):self.build()
    def test_nested_output(self):
        with self.assertRaisesRegex(ValueError,"outside"):self.build([self.root])
    def test_zip_in_folder(self):
        (self.old/"extra.zip").touch()
        with self.assertRaisesRegex(ValueError,"ZIP in ordinary"):self.build()
    def test_disappears(self):
        def remove():
            self.photo.unlink()
            return True
        with self.assertRaises((OSError,ValueError)):self.build(confirm=remove)
        self.assertFalse(list(self.root.glob("Merged-*")))
    def test_late_content(self):
        old=self.photo.stat()
        def change():
            self.photo.write_bytes(b"X"+self.pic[1:])
            os.utime(self.photo,ns=(old.st_atime_ns,old.st_mtime_ns))
            return True
        with self.assertRaises(ValueError):self.build(confirm=change)
        self.assertFalse(list(self.root.glob("Merged-*")))
    def test_new_input_after_write(self):
        def update(*args):
            (self.old/"new.jpg").write_bytes(self.pic)
            return []
        with patch.object(merge,"repair",update):
            with self.assertRaisesRegex(ValueError,"changed"):self.build()
        self.assertTrue(list(self.root.glob("Incomplete-*")))
    def test_mtime(self):
        os.utime(self.photo,(1600000000,1600000000))
        out=self.build()
        self.assertEqual(next((out/"Library").iterdir()).stat().st_mtime_ns,self.photo.stat().st_mtime_ns)
    def test_bad_workers(self):
        for workers in (0,7):
            with self.assertRaises(ValueError):self.build(workers=workers)
    def test_parallel_error(self):
        for i in range(12):(self.old/f"{i}.jpg").write_bytes(self.pic+str(i).encode())
        with patch.object(merge,"repair",side_effect=OSError("full")):
            with self.assertRaises(OSError):self.build()
        self.assertFalse(list(self.root.glob("Merged-*")))
    def test_equal_parallel(self):
        entries={}
        for n in range(40):
            name=f"{n}.jpg"
            entries[name]=self.pic[:2]+b'\xff\xfe\x00\x03'+bytes([n+40])+self.pic[2:]
            entries[name+".json"]=json.dumps({"title":name,"photoTakenTime":{"timestamp":str(1700000000+n)}})
        z=self.archive(1,entries)
        first=self.build(zips=[z],workers=1)
        for n in (2,3,4,6):
            out=self.build(zips=[z],workers=n)
            self.assertEqual((out/"Checksums.json").read_bytes(),(first/"Checksums.json").read_bytes())
    def test_launcher_extra(self):
        subprocess.run(["./scripts/Merge Takeouts.command","--add",self.old,"--out",self.root],input=b"\nMERGE\n",check=True)
        self.assertEqual(len(list(self.root.glob("Merged-*"))),1)
    def test_browser_choices(self):
        with patch("builtins.input",side_effect=["t","f","p","d"]), patch.object(merge,"choose",side_effect=[self.root,self.old]),patch("merge.subprocess.run") as mock:
            mock.return_value.returncode=0
            mock.return_value.stdout=os.fsencode(self.photo)+b"\0\n"
            self.assertEqual(merge.select_sources(),([self.root],[self.old,self.photo]))
if __name__=="__main__":unittest.main()
