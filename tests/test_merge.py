import unittest, tempfile, subprocess, json, zipfile
from pathlib import Path
import merge

class Test(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name)
        self.a,self.b=self.root/"A",self.root/"B"
        self.a.mkdir()
        self.b.mkdir()
    def image(self,color="red",ext="jpg"):
        path=self.root/("img."+ext)
        subprocess.run(["ffmpeg","-loglevel","error","-y","-f","lavfi","-i","color=c="+color+":s=64x64","-frames:v","1",str(path)],check=True)
        return path.read_bytes()
    def put(self,folder,entries,part=1):
        p=folder/f"takeout-{part:03d}.zip"
        with zipfile.ZipFile(p,'w') as z:
            for n,v in entries.items(): z.writestr("Takeout/Google Photos/"+n,v)
        return p
    def metadata(self,t=1700000000,g=-12.345):
        return json.dumps(dict(photoTakenTime=dict(timestamp=str(t)),geoData=dict(latitude=g,longitude=-77.56),people=[dict(name="Sample")]))
    def build(self):
        allz={p:merge.hashed(p) for p in self.root.glob("*/*.zip")}
        out=merge.run(self.a,self.b,self.root,lambda:True)
        for p,h in allz.items(): self.assertEqual(merge.hashed(p),h)
        return out,[json.loads(l) for l in (out/"Files.jsonl").read_text().splitlines()]
    def test_merge(self):
        jpg=self.image()
        self.put(self.a,{"2023/a.jpg":jpg,"album/b.jpg":jpg,"2023/p.png":self.image(ext="png"),"2023/v.mp4":self.image(ext="mp4"),"album/metadata.json":"{}"})
        self.put(self.a,{"2023/"+k+".supplemental-metadata.json":self.metadata() for k in ["a.jpg","p.png","v.mp4"]},2)
        self.put(self.b,{"2023/a.jpg":self.image("blue"),"2023/a.jpg.json":self.metadata(),"x.jpg":jpg,"bad.xyz":"unknown"})
        self.assertIsNone(merge.run(self.a,self.b,self.root,lambda:False))
        self.assertFalse(list(self.root.glob("Merged*")))
        out,rows=self.build()
        self.assertEqual(len(rows),4)
        self.assertEqual(len(rows[0]["sources"]),3)
        for row in rows: self.assertEqual(row["changes"],["UTC date","GPS"],row)
        self.assertIn("Sample",(out/"Metadata.jsonl").read_text())
        self.assertIn("bad.xyz",(out/"Review.txt").read_text())
    def test_conflicts(self):
        jpg=self.image()
        for n,p in enumerate((self.a,self.b)):
            self.put(p,{"a.jpg":jpg,"a.jpg.json":self.metadata(1700000000+n,n+1),"orphan.jpg.json":self.metadata()})
        out,rows=self.build()
        self.assertEqual(rows[0]["sha256"],rows[0]["output_sha256"])
        self.assertIn("GPS conflict",rows[0]["review"])
        self.assertIn("date conflict",rows[0]["review"])
        self.assertIn("unmatched",(out/"Review.txt").read_text())
    def test_independent_embedded_conflicts(self):
        for folder,color,tags in (
            (self.a,"red",["-GPSLatitude=1","-GPSLatitudeRef=N","-GPSLongitude=2","-GPSLongitudeRef=E"]),
            (self.b,"blue",["-DateTimeOriginal=2010:02:01 00:01:02"])):
            self.image(color)
            f=self.root/"img.jpg"
            subprocess.run(["exiftool","-overwrite_original",*tags,f],check=True)
            self.put(folder,{"a.jpg":f.read_bytes(),"a.jpg.json":self.metadata()})
        out,rows=self.build()
        for row,changes,issue,date,coords in (
            (rows[0],["UTC date"],"existing GPS differs","2023:11:14 22:13:20",(1,2)),
            (rows[1],["GPS"],"existing time differs, possibly timezone","2010:02:01 00:01:02",(-12.345,-77.56))):
            self.assertEqual(row["changes"],changes)
            self.assertIn(issue,row["review"])
            tags=json.loads(subprocess.check_output(["exiftool","-j","-n",out/"Library"/row["file"]]))[0]
            self.assertEqual(tags["DateTimeOriginal"],date)
            self.assertTrue(merge.matches(tags,coords))

    def test_independent_sidecar_conflicts(self):
        a,b=self.image(),self.image("blue")
        for n,folder in enumerate((self.a,self.b)):
            self.put(folder,{"a.jpg":a,"a.jpg.json":self.metadata(g=n+1),
                             "b.jpg":b,"b.jpg.json":self.metadata(t=1700000000+n)})
        _,rows=self.build()
        self.assertEqual(rows[0]["changes"],["UTC date"])
        self.assertIn("GPS conflict",rows[0]["review"])
        self.assertEqual(rows[1]["changes"],["GPS"])
        self.assertIn("date conflict",rows[1]["review"])

    def test_existing(self):
        self.image()
        f=self.root/"img.jpg"
        subprocess.run(["exiftool","-DateTimeOriginal=2010:02:01 00:01:02","-GPSLatitude=1","-GPSLatitudeRef=N","-GPSLongitude=2","-GPSLongitudeRef=E",str(f)],check=True)
        self.put(self.a,{"a.jpg":f.read_bytes(),"a.jpg.json":self.metadata()})
        self.put(self.b,{"a.jpg":f.read_bytes()})
        out,rows=self.build()
        self.assertEqual(rows[0]["sha256"],rows[0]["output_sha256"])
        self.assertIn("existing GPS differs",rows[0]["review"])
    def test_corrupt(self):
        p=self.put(self.a,{"x.jpg":b"ABC123"})
        self.put(self.b,{"x.jpg":b"other"})
        p.write_bytes(p.read_bytes().replace(b"ABC123",b"ABC456"))
        with self.assertRaises(zipfile.BadZipFile): self.build()
    def test_missing(self):
        self.put(self.a,{"x.jpg":"data"},2)
        with self.assertRaises(ValueError): merge.parts(self.a)
    def test_more_formats(self):
        self.image()
        heic=self.root/"test.heic"
        subprocess.run(["sips","-s","format","heic",str(self.root/"img.jpg"),"--out",str(heic)],check=True)
        self.put(self.a,{"x.heic":heic.read_bytes(),"x.heic.json":self.metadata()})
        self.put(self.b,{"x.mov":self.image(ext="mov"),"x.mov.json":self.metadata()})
        out,rows=self.build()
        for row in rows: self.assertEqual(row["changes"],["UTC date","GPS"],row)
    def test_reject(self):
        from unittest.mock import patch
        original=merge.Exif.tags
        def simulate(exif,path):
            tags=original(exif,path)
            if path.name.startswith("candidate."): tags["ImageDataHash"]="broken"
            return tags
        jpg=self.image()
        self.put(self.a,{"x.jpg":jpg,"x.jpg.json":self.metadata()})
        self.put(self.b,{"x.jpg":jpg})
        with patch.object(merge.Exif,"tags",simulate): out,rows=self.build()
        self.assertEqual((out/"Library"/rows[0]["file"]).read_bytes(),jpg)
        self.assertIn("edit rejected, original kept",rows[0]["review"])
    def test_ambiguous(self):
        self.put(self.a,{"x.jpg":self.image(),"x.jpg.json":json.dumps({"title":"other.jpg","photoTakenTime":{"timestamp":"1234567"}})})
        self.put(self.b,{"x.jpg":self.image("green"),"x.jpg.json":"invalid"})
        out,rows=self.build()
        self.assertEqual(len(rows),2)
        for row in rows: self.assertEqual(row["changes"],[])
        self.assertIn("ambiguous JSON",rows[0]["review"])
        self.assertIn("Unclassified",(out/"Review.txt").read_text())
    def pair(self):
        self.put(self.a,{"a.jpg":self.image(),"a.jpg.json":self.metadata()})
        self.put(self.b,{"b.jpg":self.image("blue"),"b.jpg.json":self.metadata()})
    def test_mixed_numbering(self):
        self.pair()
        self.put(self.a,{"c.jpg":b"x"},3)
        (self.a/"renamed.zip").touch()
        with self.assertRaises(ValueError): merge.parts(self.a)
    def test_nested(self):
        self.pair()
        sub=self.a/"hidden"
        sub.mkdir()
        self.put(sub,{"c.jpg":b"x"})
        with self.assertRaises(ValueError): merge.parts(self.a)
    def test_final_count(self):
        self.pair()
        with self.assertRaisesRegex(ValueError,"ZIP counts"):
            merge.run(self.a,self.b,self.root,lambda:True,(1,2))
    def test_duplicate_account(self):
        self.pair()
        (self.b/"takeout-001.zip").write_bytes((self.a/"takeout-001.zip").read_bytes())
        with self.assertRaisesRegex(ValueError,"identical ZIP"): self.build()
    def test_path(self):
        self.pair()
        self.put(self.a,{"../bad.jpg":b"hello"})
        with self.assertRaisesRegex(ValueError,"ZIP path"): self.build()
    def test_timestamp(self):
        for stamp in (0,999999999999,True,"not a time"):
            item=merge.Item(None,None,"","","",metadata=[{"photoTakenTime":{"timestamp":stamp}}])
            issues=set()
            self.assertEqual(merge.values([item],issues),(None,None))
            self.assertIn("invalid date",issues)
    def test_invalid(self):
        self.put(self.a,{"x.jpg":self.image(),"x.jpg.json":'{"photoTakenTime":{"timestamp":"1","timestamp":"1700000000"}}'})
        self.put(self.b,{"y.jpg":self.image("blue"),"y.jpg.json":self.metadata(g=True)})
        out,rows=self.build()
        self.assertIn("invalid GPS",rows[1]["review"])
        self.assertIn("x.jpg.json",(out/"Review.txt").read_text())
        self.assertEqual(rows[0]["sha256"],rows[0]["output_sha256"])
        self.assertEqual(rows[1]["changes"],["UTC date"])
    def test_unclassified(self):
        pic=self.image()
        self.pair()
        self.put(self.a,{"mystery":pic,"empty.jpg":b"","c.jpg":self.image("green")})
        out,rows=self.build()
        self.assertEqual((out/"Unclassified"/"0000001.bin").read_bytes(),pic)
        self.assertIn("empty.jpg",(out/"Review.txt").read_text())
    def test_bad_json_suffix(self):
        self.pair()
        self.put(self.b,{"x(1).jpg":self.image("blue"),"x.jpg(1).json":self.metadata()})
        out,rows=self.build()
        self.assertIn("ambiguous JSON",rows[1]["review"])
    def test_sidecars(self):
        self.pair()
        self.put(self.b,{"a.jpg":self.image("blue"),"a.jpg.json":self.metadata(),"a.jpg.supplemental-metadata.json":self.metadata()})
        out,rows=self.build()
        self.assertIn("multiple sidecars for one file",rows[1]["review"])
        self.assertFalse(rows[1]["changes"])
    def test_motion_pair(self):
        self.pair()
        self.put(self.b,{"a.jpg":self.image("blue"),"a.jpg.json":self.metadata(),"a.mov":self.image("blue","mov")})
        out,rows=self.build()
        self.assertEqual(Path(rows[1]["file"]).stem,Path(rows[2]["file"]).stem)
        self.assertFalse(rows[1]["changes"])
        self.assertIn("possible paired motion photo",rows[1]["review"])
    def test_tag_loss(self):
        from unittest.mock import patch
        self.pair()
        original=merge.Exif.tags
        def drop(self,path):
            data=original(self,path)
            if path.name.startswith("candidate."): data["_raw"].pop("File:Comment",None)
            else: data["_raw"]["File:Comment"]="existing"
            return data
        with patch.object(merge.Exif,"tags",drop):
            out,rows=self.build()
        for row in rows:self.assertIn("edit rejected, original kept",row["review"])
    def test_geo_off(self):
        self.pair()
        out=merge.run(self.a,self.b,self.root,lambda:True,(1,1),False)
        for row in (out/"Files.jsonl").read_text().splitlines():
            self.assertEqual(json.loads(row)["changes"],["UTC date"])
    def test_disk_full(self):
        from unittest.mock import patch
        self.pair()
        with patch("merge.shutil.disk_usage") as d:
            d.return_value.free=0
            with self.assertRaisesRegex(ValueError,"Insufficient"):self.build()
        self.assertFalse(list(self.root.glob("Merged-*")))
    def test_interrupted(self):
        from unittest.mock import patch
        self.pair()
        with patch("merge.repair",side_effect=KeyboardInterrupt):
            with self.assertRaises(KeyboardInterrupt):self.build()
        self.assertTrue(list(self.root.glob("Incomplete-*/.nomedia")))
        self.assertFalse(list(self.root.glob("Merged-*")))
    def test_late_change(self):
        self.pair()
        def changed():
            self.put(self.b,{"c.jpg":b"x"},2)
            return True
        with self.assertRaisesRegex(ValueError,"changed after preview"):merge.run(self.a,self.b,self.root,changed)
    def test_post_copy(self):
        self.pair()
        out,rows=self.build()
        path=out/"Library"/rows[0]["file"]
        path.write_bytes(b"broken")
        with self.assertRaisesRegex(ValueError,"Verification failed"):merge.verify(out)
    def test_missing_report(self):
        self.pair()
        out,rows=self.build()
        (out/"Metadata.jsonl").unlink()
        with self.assertRaises(FileNotFoundError):merge.verify(out)
    def test_unicode(self):
        self.pair()
        self.put(self.b,{"旅行 café.jpg":self.image("blue"),"旅行 café.jpg.json":self.metadata()})
        out,rows=self.build()
        self.assertEqual(rows[1]["changes"],["UTC date","GPS"])
    def test_launcher(self):
        self.pair()
        subprocess.run(["./scripts/Merge Takeouts.command",self.a,self.b,self.root],input=b"1\n1\nGPS\nMERGE\n",check=True)
        subprocess.run(["./scripts/Verify Merge.command",next(self.root.glob("Merged-*"))],check=True)
    def test_mixed_set(self):
        self.pair()
        self.put(self.a,{"a.jpg":"new"},2).rename(self.a/"takeout-other-002.zip")
        with self.assertRaisesRegex(ValueError,"Mixed exports"):self.build()
    def test_partial(self):
        self.pair()
        (self.b/"takeout-002.zip.crdownload").touch()
        with self.assertRaisesRegex(ValueError,"Unfinished"):self.build()
    def test_truncated_and_appended(self):
        x=self.image()
        self.put(self.a,{"x.jpg":x[:-2],"x.jpg.json":self.metadata()})
        self.put(self.b,{"x.jpg":x+b"fake motion video","x.jpg.json":self.metadata()})
        out,rows=self.build()
        for row in rows:
            self.assertEqual(row["sha256"],row["output_sha256"])
            self.assertIn("missing end marker or appended data",row["review"])
    def test_video_audio(self):
        self.pair()
        movie=self.root/"movie.mp4"
        subprocess.run(["ffmpeg","-loglevel","error","-f","lavfi","-i","color=c=blue:s=64x64","-f","lavfi","-i","anullsrc","-t","1","-c:a","aac",movie],check=True)
        self.put(self.b,{"video.mp4":movie.read_bytes(),"video.mp4.json":self.metadata()})
        out,rows=self.build()
        def packets(path):
            return subprocess.check_output(["ffmpeg","-loglevel","error","-i",path,"-map","0","-c","copy","-f","streamhash","-hash","sha256","-"])
        self.assertEqual(packets(movie),packets(out/"Library"/rows[1]["file"]))
        self.assertEqual(rows[1]["changes"],["UTC date","GPS"])
    def test_same_path_across_parts(self):
        self.pair()
        self.put(self.a,{"a.jpg":self.image("green")},2)
        out,rows=self.build()
        self.assertEqual(len(rows),3)
        self.assertIn("repeated source path",rows[0]["review"])
        self.assertFalse(rows[0]["changes"])
    def test_output_inside_source(self):
        self.pair()
        with self.assertRaisesRegex(ValueError,"outside"):
            merge.run(self.a,self.b,self.a,lambda:True)
if __name__=="__main__": unittest.main()
