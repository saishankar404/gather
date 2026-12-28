"""Google Takeout exports and local photo selections to a new local library. Inputs are read-only."""
import argparse, unicodedata, hashlib, json, math, os, re, shutil, stat, subprocess, sys, tempfile, zipfile
from collections import defaultdict, Counter, deque
from concurrent.futures import ThreadPoolExecutor
import threading
import progress
import resume
import transfer
from progress import Overall, Progress, advance, interactive
from contextlib import ExitStack, nullcontext, closing
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path, PurePosixPath
from local_inputs import Local, canonical, collect, inside

CHUNK = 1024 * 1024
MEDIA = set("jpg jpeg png heic heif avif webp gif bmp tif tiff dng cr2 cr3 nef arw raf rw2 orf raw mp4 mov m4v avi mkv webm 3gp mpg mpeg mts m2ts wmv asf mod m2t 3g2".split())
EDIT = {"jpg":"JPEG","jpeg":"JPEG","png":"PNG","heic":"HEIC","mp4":"MP4","mov":"MOV"}
TOOL = shutil.which("exiftool") or "/opt/homebrew/bin/exiftool"

def require(ok, message):
    if not ok:
        raise ValueError(message)

def digest(stream, out=None):
    h = hashlib.sha256()
    dirty=0
    for block in iter(lambda: stream.read(CHUNK), b""):
        h.update(block)
        if out:
            require(out.write(block)==len(block),"Short write")
            dirty+=len(block)
            if dirty>=transfer.SYNC:
                out.flush()
                os.fsync(out.fileno())
                dirty=0
        advance(len(block))
    return h.hexdigest()

def ordered(function, jobs, workers):
    # Keep at most two tasks per worker queued. Join writers before closing ZIPs.
    if workers==1:
        yield from map(function,jobs)
        return
    with ThreadPoolExecutor(max_workers=workers) as pool:
        pending=deque()
        for job in jobs:
            pending.append(pool.submit(function,job))
            if len(pending)>=2*workers:
                yield pending.popleft().result()
        while pending:
            yield pending.popleft().result()

def hashed(path):
    with path.open("rb") as f:
        return digest(f)

@dataclass
class Item:
    archive: zipfile.ZipFile
    info: zipfile.ZipInfo
    source: str
    sha: str
    ext: str
    metadata: list = field(default_factory=list)
    issues: list = field(default_factory=list)
    pair: str = ""
    prefixes: tuple = ()

    def read(self):
        if isinstance(self.info, Local): return self.info.open()
        return self.archive.open(self.info)

def same(a,b):
    with a.read() as x, b.read() as y:
        while True:
            block = x.read(CHUNK)
            if block != y.read(CHUNK): return False
            if not block: return True

def parts(folder):
    files=[]
    for path in folder.iterdir():
        if path.name.startswith("._") or path.name==".DS_Store": continue
        require(not path.name.lower().endswith((".crdownload",".part",".download",".tmp")), "Unfinished download "+str(path))
        if path.is_dir():
            require(not any(p.suffix.lower()==".zip" for p in path.rglob("*")), "Nested ZIPs under "+str(path))
            continue
        if path.suffix.lower()==".zip":
            require(path.is_file() and not path.is_symlink(),"Unexpected ZIP link "+str(path))
            files.append(path)
    require(files, f"No ZIPs directly in {folder}")
    matches=[re.fullmatch(r"(.+)-(\d{3,})\.zip",p.name,re.I) for p in files]
    require(all(matches),"Use the original numbered Takeout ZIP filenames in "+str(folder))
    require(len({m[1] for m in matches})==1,"Mixed exports in "+str(folder))
    require(sorted(int(m[2]) for m in matches)==list(range(1,len(files)+1)), "Missing or repeated ZIP number in "+str(folder))
    return sorted(files)

def unique_keys(pairs):
    obj=dict(pairs)
    require(len(obj)==len(pairs),"Repeated JSON key")
    return obj

def invalid_constant(value):
    raise ValueError("Non-finite JSON number")

def load_record(raw):
    data=json.loads(raw,object_pairs_hook=unique_keys,parse_constant=invalid_constant)
    json.dumps(data,allow_nan=False)
    return data

def scan(inputs, stack, extra, inventory, journal=None, fuse=False, overall=None):
    groups, paths, records, other = {}, defaultdict(list), [], []
    entries=0
    large={}
    trust_cache=True
    zip_index=0
    def accept(account, archive, entry, source):
        nonlocal entries
        entries+=1
        name=entry.filename
        ext=PurePosixPath(name).suffix.lower()[1:]
        item=Item(archive,entry,source,"",ext)
        data=None
        seen_bytes=None
        compared=None
        # ZIP digest and local inventory were bound before this scan. Read JSON
        # afresh so the journal never contains names of people, GPS or comments.
        key="entry:"+str(entries)
        small_json=ext=="json" and entry.file_size<=8*CHUNK
        cached=journal.get(key) if journal and trust_cache and not small_json else None
        if cached is not None:
            item.sha=cached
            if entry.file_size>transfer.BLOCK:
                item.prefixes=journal.get("prefixes:"+item.sha) or ()
        elif small_json:
            with item.read() as stream:
                raw=stream.read()
                item.sha=hashlib.sha256(raw).hexdigest()
                try: data=load_record(raw)
                except (ValueError,UnicodeError): pass
        else:
            with item.read() as stream:
                if entry.file_size<=transfer.BLOCK:
                    # Compare a duplicate with the bytes already in RAM from this scan.
                    seen_bytes=stream.read()
                    require(len(seen_bytes)==entry.file_size,"Short input read")
                    item.sha=hashlib.sha256(seen_bytes).hexdigest()
                else:
                    item.sha,item.prefixes,compared=transfer.fingerprint(stream,entry.file_size,large)
                    if item.sha not in groups and ext in MEDIA:
                        # Same header but distinct media: avoid a speculative full read
                        # on every subsequent file with this ambiguous prefix.
                        hint=(entry.file_size,item.prefixes[0])
                        large[hint]=None if hint in large else item
                        if journal: journal.put("prefixes:"+item.sha,item.prefixes,False)
                    elif ext not in MEDIA and journal:
                        journal.put("prefixes:"+item.sha,item.prefixes,False)
            if journal: journal.put(key,item.sha,False)
        if isinstance(entry,Local):
            inventory.append(dict(account=account,name=name,size=entry.file_size,
                                  sha256=item.sha,mtime_ns=entry.stamp[3]))
        if isinstance(data,dict):
            records.append((account,name,source,data))
            return 0
        if ext not in MEDIA or not entry.file_size:
            other.append(item)
            return 0
        paths[account,name].append(item)
        group=groups.setdefault(item.sha,[])
        if group:
            paired="equal:"+str(entries)
            if not journal or not trust_cache or journal.get(paired)!=item.sha:
                if seen_bytes is not None:
                    with group[0].read() as original:
                        equal=original.read()==seen_bytes
                else:
                    equal=compared is group[0] or same(item,group[0])
                require(equal,"Byte comparison failed "+source)
                if journal: journal.put(paired,item.sha,False)
        group.append(item)
        return 1

    for account, files in inputs.items():
        count = 0
        for part,path in enumerate(files):
            if progress.observer:
                progress.observer("source",path=str(path.parent),part=part,parts=len(files))
            print("Checking",account,path.name,flush=True)
            archive_key="archive:"+str(zip_index)
            trust_cache=not fuse or bool(journal and journal.get(archive_key))
            if fuse and trust_cache:
                size=inventory[zip_index]["size"]
                with Progress("ZIP",1,size,overall=overall,estimate=0) as bar,bar.track(size):
                    inventory[zip_index]["sha256"]=hashed(path)
                journal.bind(archive_key,inventory[zip_index])
            if fuse and not trust_cache:
                reader=transfer.ArchiveReader(stack.enter_context(path.open("rb")))
                z=stack.enter_context(zipfile.ZipFile(reader))
                reader.scanning=True
            else:
                z=stack.enter_context(zipfile.ZipFile(path))
            with Progress("Scan ZIP",sum(not e.is_dir() for e in z.infolist()),sum(e.file_size for e in z.infolist() if not e.is_dir()),overall=overall,estimate=inventory[zip_index]["size"]) as bar:
                for entry in z.infolist():
                    if entry.is_dir():
                        require(not entry.file_size,"Non-empty ZIP directory")
                        continue
                    name = entry.filename
                    require(entry.orig_filename==name and not PurePosixPath(name).is_absolute()
                            and not any(part in ("",".","..") for part in name.split("/")), "Invalid ZIP path "+repr(name))
                    source = f"{account}/{path.name}/{name}"
                    require(not stat.S_ISLNK(entry.external_attr >> 16), "Unexpected link "+source)
                    with bar.track(entry.file_size):
                        count+=accept(account,z,entry,source)
            if fuse and not trust_cache:
                inventory[zip_index]["sha256"]=reader.finish()
                if journal: journal.bind(archive_key,inventory[zip_index])
            zip_index+=1
        require(count, "No recognized media in "+account)
    trust_cache=True
    if fuse:
        require(len({i["sha256"] for i in inventory})==len(inventory),"Repeated identical ZIP. Check both accounts.")
        if journal: journal.bind("ZIP contents",inventory)
    for label,(base,files) in extra.items():
        if progress.observer: progress.observer("source",path=str(base),part=0,parts=1)
        print("Checking",label,base,len(files),"files",flush=True)
        with Progress("Scan folder",len(files),sum(e.file_size for e in files),overall=overall) as bar:
            for entry in files:
                with bar.track(entry.file_size):
                    accept(label,None,entry,f"{label}/{entry.filename}")
    require(groups,"No recognized photos or videos")
    for items in paths.values():
        if len(items)>1:
            for item in items: item.issues.append("repeated source path")
    # A still image and its movie may form a paired asset. Avoid editing either component.
    siblings=defaultdict(list)
    for (account,name),items in paths.items():
        siblings[account,str(PurePosixPath(name).with_suffix(""))].extend(items)
    for items in siblings.values():
        if any(i.ext in ("jpg","jpeg","heic","heif") for i in items) and any(i.ext in ("mp4","mov") for i in items):
            for item in items:
                item.issues.append("possible paired motion photo")
                item.pair=min(x.sha for x in items)
    require(entries==sum(map(len,groups.values()))+len(records)+len(other),"Missing input entries")
    return groups,paths,records,other

def attach(paths,records):
    # Match inside one account and one album, even across archive parts.
    for account,name,source,data in records:
        if not any(k in data for k in ("photoTakenTime","geoData","geoDataExif","googlePhotosOrigin","people")):
            yield source,data,"","album or other JSON"
            continue
        path=PurePosixPath(name)
        base=re.sub(r'(?:\.supplemental-metadata)?\.json$', '',path.name,flags=re.I)
        candidates={base}
        m=re.fullmatch(r'(.+)(\.[^.()]+)(\(\d+\))',base)
        if m: candidates.add(m[1]+m[3]+m[2])
        hits=[i for n in candidates for i in paths.get((account,str(path.parent/n)),[])]
        title=data.get("title")
        # Google sometimes truncates the supplemental suffix. Require exact title
        # and an exact media filename before accepting that pattern.
        if not hits and isinstance(title,str) and title and PurePosixPath(title).name==title:
            suffix=base[len(title):]
            if base.startswith(title+".") and len(suffix)>=5 and ".supplemental-metadata".startswith(suffix):
                hits=paths.get((account,str(path.parent/title)),[])
                candidates.add(title)
        if len(hits)!=1 or (("title" in data or m or account.startswith("Local")) and title!=PurePosixPath(hits[0].info.filename).name):
            for hit in hits: hit.issues.append("ambiguous JSON")
            yield source,data,"","unmatched or ambiguous JSON"
        else:
            if hits[0].metadata: hits[0].issues.append("multiple sidecars for one file")
            hits[0].metadata.append(data)
            yield source,data,hits[0].sha,"matched"

def values(group, issues):
    # Pre-existing source or pairing issues make the entire match unsafe.
    # Validation below can instead disqualify just one field.
    unsafe_match=bool(issues)
    dates,coords=set(),set()
    for item in group:
        for data in item.metadata:
            if "photoTakenTime" in data:
                try:
                    ts=int(str(data["photoTakenTime"]["timestamp"]))
                    if ts==0 or ts>datetime.now(timezone.utc).timestamp()+86400 or ts < -5364662400:
                        raise ValueError()
                    dates.add(datetime.fromtimestamp(ts,timezone.utc).strftime("%Y:%m:%d %H:%M:%S"))
                except (TypeError,ValueError,KeyError,OverflowError,OSError):
                    issues.add("invalid date")
            for key in ("geoDataExif","geoData"):
                geo=data.get(key)
                if geo is None: continue
                try:
                    if any(type(geo[k]) not in (float,int) for k in ("latitude","longitude")): raise ValueError()
                    lat,lon=float(geo["latitude"]),float(geo["longitude"])
                    if not (-90<=lat<=90 and -180<=lon<=180): raise ValueError()
                    if lat or lon: coords.add((lat,lon))
                except (KeyError,TypeError,ValueError,OverflowError): issues.add("invalid GPS")
    if len(dates)>1: issues.add("date conflict")
    if len(coords)>1: issues.add("GPS conflict")
    if unsafe_match: return None,None
    return (next(iter(dates)) if len(dates)==1 and "invalid date" not in issues else None,
            next(iter(coords)) if len(coords)==1 and "invalid GPS" not in issues else None)

class Exif:
    def __enter__(self):
        self.p=subprocess.Popen([TOOL,"-config","","-stay_open","True","-@","-"],stdin=subprocess.PIPE,
                                stdout=subprocess.PIPE,text=True,encoding="utf-8")
        return self
    def __exit__(self,*args):
        self.p.stdin.close()
        self.p.stdout.close()
        require(self.p.wait()==0,"ExifTool process failed")
    def call(self,*args):
        require(all("\n" not in s and "\r" not in s for s in args),"Unexpected newline in path")
        self.p.stdin.write("\n".join(args)+"\n-execute\n")
        self.p.stdin.flush()
        result=[]
        for line in self.p.stdout:
            if line.strip()=="{ready}": return "".join(result)
            result.append(line)
        raise RuntimeError("ExifTool stopped")
    def tags(self,path):
        return self.inspect(path,True)
    def inspect(self,path,hash_media):
        payload=self.call("-j","-n","-G1:4","-a","-api","LargeFileSupport=1","-api","ImageHashType=SHA256",
                          *(["-ImageDataHash"] if hash_media else []),"-all",str(path))
        raw=load_record(payload)[0]
        tags={}
        for k,v in raw.items():
            key=k.split(":")[-1]
            if key not in tags or k.startswith("Composite:"): tags[key]=v
        tags["_raw"]=raw
        return tags

def preserved(old,new,video,date):
    def stable(tags):
        result=Counter()
        for k,v in tags["_raw"].items():
            if k=="SourceFile" or k.startswith(("System:","Composite:")): continue
            if k=="QuickTime:MediaDataOffset": continue
            if k=="QuickTime:MediaDataSize" and old.get("FileType")=="HEIC": continue
            if video and date and k=="QuickTime:CreateDate" and str(v).startswith("0000:00:00"): continue
            result[re.sub(r":Copy[0-9]+:",":",k),json.dumps(v,sort_keys=True)]+=1
        return result
    return not (stable(old)-stable(new))

def repair(exif,path,date,gps,issues):
    ext=path.suffix[1:]
    if ext not in EDIT:
        issues.add("format copied unchanged")
        return []
    # Avoid rewriting a truncated image or dropping an appended video/trailer.
    if ext in ("jpeg","jpg","png"):
        end=b"\xff\xd9" if ext!="png" else b"IEND\xaeB\x60\x82"
        with path.open("rb") as check:
            check.seek(max(0,path.stat().st_size-len(end)))
            if check.read()!=end:
                issues.add("missing end marker or appended data")
                return []
    may_edit=bool(date or gps)
    old=exif.tags(path) if may_edit else exif.inspect(path,False)
    if old.get("FileType")!=EDIT[ext] or any(k in old for k in ("Warning","Error","MotionPhoto","MicroVideo","MotionPhotoVersion","MicroVideoOffset","ContentIdentifier","LivePhotoVideoIndex","EmbeddedVideoType","Trailer","AnimationIterations","AnimationFrames")) or (may_edit and not old.get("ImageDataHash")):
        issues.add("unsupported or unusual media")
        return []
    video=ext in ("mp4","mov")
    times=[str(v) for k,v in old["_raw"].items()
           if k.split(":")[-1] in ("DateTimeOriginal","CreateDate","CreationDate","TrackCreateDate","MediaCreateDate","DateCreated","TimeCreated","CreationTime","DateTimeCreated","GPSDateTime","GPSDateStamp","GPSTimeStamp")
           and not (video and str(v).startswith("0000:00:00"))]
    if date and not times and any(k in old for k in ("OffsetTimeOriginal","SubSecTimeOriginal","TimeZoneOffset")):
        issues.add("partial time metadata")
        date=None
    if times:
        if date and any(t[:19]!=date for t in times): issues.add("existing time differs, possibly timezone")
        date=None
    elif not date: issues.add("no reliable capture date")
    if any(k.startswith("GPS") and k!="GPSVersionID" for k in old):
        if gps and not matches(old,gps): issues.add("existing GPS differs")
        gps=None
    args,changes=[],[]
    if date:
        if video:
            args+=["-Keys:CreationDate="+date+"+00:00","-QuickTime:CreateDate="+date]
        else:
            args+=["-EXIF:DateTimeOriginal="+date,"-EXIF:OffsetTimeOriginal=+00:00"]
        changes.append("UTC date")
    if gps:
        a,b=gps
        if video: args.append(f"-Keys:GPSCoordinates={a} {b}")
        else: args += [f"-EXIF:GPSLatitude={abs(a)}",f"-EXIF:GPSLongitude={abs(b)}",
                       "-EXIF:GPSLatitudeRef="+("S" if a<0 else "N"),"-EXIF:GPSLongitudeRef="+("W" if b<0 else "E")]
        changes.append("GPS")
    if not args: return []
    tmp=path.with_name("candidate."+path.name)
    try:
        result=exif.call("-api","LargeFileSupport=1","-n",*args,"-o",str(tmp),str(path))
        if tmp.exists() and result.strip()=="1 image files created":
            new=exif.tags(tmp)
            ok=not any(k in new for k in ("Error","Warning"))
            ok &= old["ImageDataHash"]==new.get("ImageDataHash")
            ok &= preserved(old,new,video,date)
            if date:
                ok &= (new.get("CreationDate")==date+"+00:00" and new.get("CreateDate")==date if video
                       else new.get("DateTimeOriginal")==date and new.get("OffsetTimeOriginal")=="+00:00")
            if gps: ok &= matches(new,gps)
            for k in ("DateTimeOriginal","OffsetTimeOriginal","CreateDate","CreationDate","GPSLatitude","GPSLongitude"):
                if k in old and not (video and date and k=="CreateDate"):
                    ok &= new.get(k)==old[k]
            if ok:
                tmp.replace(path)
                return changes
        issues.add("edit rejected, original kept")
        return []
    finally:
        tmp.unlink(missing_ok=True)

def matches(tags,gps):
    try: return all(math.isclose(float(tags[k]),v,abs_tol=0.00001) for k,v in zip(("GPSLatitude","GPSLongitude"),gps))
    except (KeyError,ValueError,TypeError): return False

def snapshots(inputs):
    return [(p,p.stat().st_ino,p.stat().st_size,p.stat().st_mtime_ns)
            for files in inputs.values() for p in files]

def verify(root,workers=3,overall=None,estimate=None):
    # Reusable after disconnecting and reconnecting the SSD.
    entries=load_record((root/"Checksums.json").read_bytes())
    require(entries and all(n in entries for n in ("Summary.txt","Files.jsonl","Metadata.jsonl","Review.txt","Inputs.json")), "Missing reports")
    def verify_entry(pair):
        name,sha=pair
        path=root/name
        require(path.resolve().is_relative_to(root.resolve()) and not path.is_symlink(),"Unexpected path")
        with bar.track(sizes.get(name,0)):
            require(hashed(path)==sha,"Verification failed "+name)
    sizes={}
    if progress.observer or interactive(sys.stderr):
        base=root.resolve()
        for name in entries:
            path=root/name
            require(path.resolve().is_relative_to(base) and not path.is_symlink(),"Unexpected path")
            sizes[name]=path.stat().st_size
    with Progress("Verify",len(entries),sum(sizes.values()),overall=overall,estimate=estimate) as bar:
        for _ in ordered(verify_entry,entries.items(),workers): pass
    with (root/"Files.jsonl").open(encoding="utf8") as f:
        seen=set()
        for line in f:
            row=load_record(line)
            name="Library/"+row["file"]
            require(name not in seen and entries.get(name)==row["output_sha256"],"File index mismatch")
            seen.add(name)
        require(seen and seen=={n for n in entries if n.startswith("Library/")},"Incomplete file index")
    for sub in ("Library","Unclassified"):
        if not (root/sub).exists(): continue
        found={sub+"/"+p.name for p in (root/sub).iterdir() if not p.name.startswith((".DS_Store","._"))}
        require({unicodedata.normalize("NFC",n) for n in found}=={unicodedata.normalize("NFC",n) for n in entries if n.startswith(sub+"/")},"Unexpected files in "+sub)
    print("Checksums match. This checks disk copies only, not cloud completeness.")

def run(a,b,parent,confirm,counts=None,embed_gps=True):
    return merge_sources([a,b],[],parent,confirm,counts,embed_gps)

def merge_sources(takeouts, selections, parent, confirm, counts=None, embed_gps=False, workers=3, journal=None):
    require(1<=workers<=6,"Use 1 to 6 workers")
    require(Path(TOOL).is_file(),"ExifTool is required")
    parent=canonical(parent)
    require(parent.is_dir(),"Choose an existing destination folder")
    archives=list(map(canonical,takeouts))
    selections=list(selections)
    require(archives or selections,"Choose at least one input")
    for i,root in enumerate(archives):
        require(not inside(parent,root),"Choose an output outside all ZIP folders")
        require(not any(root.samefile(prev) for prev in archives[:i]),"Repeated Takeout folder")
    def zipsets():
        return {chr(65+i) if i<26 else f"Export{i+1}":parts(root) for i,root in enumerate(archives)}
    def locals_now():
        return collect(selections,archives,parent)
    inputs=zipsets()
    extra=locals_now()
    if counts is not None:
        require(tuple(map(len,inputs.values()))==tuple(counts),"ZIP counts differ from Takeout")
    before=snapshots(inputs)
    require(len({(p.stat().st_dev,ino) for p,ino,_,_ in before})==len(before),"Overlapping ZIPs")
    if journal:
        # Device and inode numbers can change on remount.
        journal.bind("selection",[[str(p),size,mtime] for p,_,size,mtime in before]+
                     [[str(e.path),e.file_size,e.stamp[3]] for _,files in extra.values() for e in files])
    inventory=[]
    def fingerprint(pair):
        account,path=pair
        size=path.stat().st_size
        with bar.track(size):
            return dict(account=account,name=path.name,size=size,sha256=hashed(path))
    # A resumed plan must authenticate cached ZIPs before using any saved scans.
    fuse=not (journal and journal.get("ZIP contents"))
    zip_size=sum(row[2] for row in before)
    length=zip_size+sum(e.file_size for _,files in extra.values() for e in files)
    overall=Overall(length,0 if fuse else zip_size)
    pairs_in=((account,p) for account,files in inputs.items() for p in files)
    if fuse:
        inventory.extend(dict(account=k,name=p.name,size=p.stat().st_size) for k,p in pairs_in)
    else:
        with Progress("ZIPs",len(before),zip_size,overall=overall) as bar:
            inventory.extend(ordered(fingerprint,pairs_in,workers))
        journal.bind("ZIP contents",inventory)
    with ExitStack() as stack:
        local_index=len(inventory)
        groups,paths,records,other=scan(inputs,stack,extra,inventory,journal,fuse,overall)
        for label,(base,files) in extra.items():
            inventory.append(dict(account=label,root=str(base),files=len(files)))
        for label,root in zip(inputs,archives):
            inventory.append(dict(account=label,root=str(root),parts=len(inputs[label])))
        if journal:
            journal.bind("inventory",inventory)
            journal.flush()
        links=list(attach(paths,records))
        del records,paths
        total=sum(len(g) for g in groups.values())
        size=sum(g[0].info.file_size for g in groups.values())
        def scratch(group):
            if not any(i.ext in EDIT and i.metadata for i in group): return 0
            return group[0].info.file_size
        sizes=sorted(map(scratch,groups.values()),reverse=True)
        overhead=sum(len(json.dumps(d)) for _,d,_,_ in links)+total*2048+100*CHUNK
        need=overhead+size+sum(i.info.file_size for i in other)+sum(sizes[:workers])
        for label,files in inputs.items(): print(label,len(files),"ZIPs")
        print(sum(len(files) for base,files in extra.values()),"local files selected")
        for path,files in extra.values():
            print(" ",path,len(files))
        print(f"{total} media entries → {len(groups)} unique files. {total-len(groups)} exact duplicates.")
        print(f"{len(other)} other or empty files go to Unclassified. {sum(s.startswith('unmatched') for *_,s in links)} unmatched metadata records.")
        continuing=bool(journal and journal.get("approved"))
        if not continuing:
            print(f"Estimated working space {need/1e9:.2f} GB. Free {shutil.disk_usage(parent).free/1e9:.2f} GB.")
        if inputs: print("Check ZIP counts against each Takeout download list.")
        print("GPS restoration enabled" if embed_gps else "GPS restoration off. Existing locations stay intact.")
        require(before==snapshots(inputs),"ZIPs changed during scan")
        if progress.observer:
            progress.observer("inventory",unique=len(groups),duplicates=total-len(groups),
                skipped=sum(i.info.file_size for g in groups.values() for i in g[1:]),
                unmatched=sum(s.startswith("unmatched") for *_,s in links),other=len(other),
                gps=embed_gps,needed=need,free=shutil.disk_usage(parent).free,approved=continuing)
        if not continuing and not confirm(): return
        require(before==snapshots(zipsets()) and extra==locals_now(),"Inputs changed after preview")
        if not continuing:
            require(shutil.disk_usage(parent).free>=need,"Insufficient output space")
        if journal:
            work=journal.workdir()
            if not continuing: journal.put("approved",True)
        else:
            work=Path(tempfile.mkdtemp(prefix="Incomplete-",dir=parent))
            (work/".nomedia").touch()
        print("Writing",work,flush=True)
        library=work/"Library"
        stage=work/".partial"
        for d in (library,stage): resume.directory(d)
        if other: resume.directory(work/"Unclassified")
        # Keep original byte streams. Only discard abandoned ExifTool edits.
        # Only remove files matching the private staging layout.
        for part in stage.iterdir():
            plain=part.name[2:] if part.name.startswith("._") else part.name
            known=re.fullmatch(r"(?:candidate\.)?Library-[0-9]{7,}_.+\.[a-z0-9]+|Unclassified-[0-9]{7,}\.bin",plain)
            require(known and resume.safe_file(part),"Unexpected staging file: "+part.name)
            if part.name.startswith(("candidate.","._")): part.unlink()
        # Reports can be rebuilt. Never write through an existing link.
        reports=("Inputs.json","Review.txt","Files.jsonl","Metadata.jsonl","Checksums.json","Summary.txt")
        for name in reports:
            if resume.safe_file(work/name): (work/name).unlink()
        (work/"Inputs.json").write_text(json.dumps(inventory,indent=2))
        review=stack.enter_context((work/"Review.txt").open("x",encoding="utf8"))
        index=stack.enter_context((work/"Files.jsonl").open("x",encoding="utf8"))
        unmatched=sum(s.startswith("unmatched") for *_,s in links)
        flagged=edits=0
        with (work/"Metadata.jsonl").open("x",encoding="utf8") as out:
            for source,data,sha,status in links:
                print(json.dumps(dict(source=source,sha256=sha,status=status,data=data)),file=out)
                if status.startswith("unmatched"):
                    print(status,repr(source),file=review)
        expected={}
        pairs,assigned={},set()
        def jobs():
            for n,(sha,group) in enumerate(groups.items(),1):
                item=next((i for i in group if i.pair),group[0])
                stem=PurePosixPath(item.info.filename).stem
                clean=re.sub(r'[^\w .()-]', '_',stem).strip(" .")[:40] or "file"
                base=f"{n:07d}_{clean}"
                if item.pair:
                    base=pairs.setdefault(item.pair,base)
                    if (base,item.ext) in assigned: base=f"{n:07d}_{clean}"
                    assigned.add((base,item.ext))
                yield n,sha,group,item,library/f"{base}.{item.ext}"
        def key(dest):
            return "done:"+dest.relative_to(work).as_posix()
        def temporary(dest):
            return stage/(dest.parent.name+"-"+dest.name)
        def copy(item,dest):
            path=temporary(dest)
            if resume.safe_file(path):
                written=transfer.resume_copy(item,path)
                if not copying.live: print(f"Resumed {dest.name}: {item.info.file_size-written:,} bytes reused, {written:,} written",flush=True)
            else:
                with item.read() as src,path.open("xb") as out:
                    require(digest(src,out)==item.sha,"Source changed")
        def left(dest,item):
            path=temporary(dest)
            used=path.stat().st_size if resume.safe_file(path) else 0
            return max(0,item.info.file_size-used)
        def saved(dest,sha):
            row=journal.get(key(dest)) if journal else None
            exists=resume.safe_file(dest)
            if row is None:
                require(not exists,"Untracked file in incomplete output: "+dest.name)
                return None
            require(row["source"]==sha,"Checkpoint mapping changed")
            if exists and hashed(dest)==row["hash"]: return row
            # A previous process could die between committing a verified edit and renaming it.
            pending=temporary(dest)
            if row["changed"] and resume.safe_file(pending) and hashed(pending)==row["hash"]:
                pending.replace(dest)
                return row
            if not checking.live: print("Rebuilding",dest.name,flush=True)
        def install(dest,source,output,issues=(),changed=()):
            # Journal first. A crash on either side of rename is safe because
            # reuse always requires the on-disk output hash to match.
            if journal: journal.put(key(dest),dict(source=source,hash=output,issues=sorted(issues),changed=changed))
            temporary(dest).replace(dest)
        def others():
            for n,item in enumerate(other,1):
                yield work/"Unclassified"/f"{n:07d}.bin",item
        reused={}
        credit=0
        output_count=len(groups)+len(other)
        output_size=size+sum(i.info.file_size for i in other)
        overall.plan(output_size,continuing)
        if continuing:
            print("Checking saved work…",flush=True)
            remaining=[]
            edit_space=[]
            with Progress("Recovery",output_count,output_size,overall=overall) as checking:
                for dest,item in others():
                    with checking.track(item.info.file_size): row=saved(dest,item.sha)
                    if row:
                        reused[dest]=row
                        credit+=item.info.file_size
                    else: remaining.append(left(dest,item))
                for _,sha,group,item,dest in jobs():
                    with checking.track(item.info.file_size): row=saved(dest,sha)
                    if row:
                        reused[dest]=row
                        credit+=item.info.file_size
                    else:
                        remaining.append(left(dest,item))
                        edit_space.append(scratch(group))
            pairs.clear()
            assigned.clear()
            need=overhead+sum(remaining)+sum(sorted(edit_space,reverse=True)[:workers])
            print(f"Reusing {len(reused)} verified files. {len(remaining)} to build.",flush=True)
        require(shutil.disk_usage(parent).free>=need,"Insufficient output space to continue")
        copying=stack.enter_context(Progress("Merge",output_count,output_size,done=len(reused),credited=credit,overall=overall))
        for dest,item in others():
            if dest not in reused:
                with copying.track(item.info.file_size):
                    copy(item,dest)
                    install(dest,item.sha,item.sha)
            expected[dest]=item.sha
            print("Unclassified",dest.name,repr(item.source),item.sha,file=review)
        # One persistent ExifTool per active thread. Only the coordinator writes reports.
        # Python 3.9.6 ZIP readers share a seek cursor. Never use one handle concurrently.
        zip_locks={item.archive:threading.Lock() for group in groups.values() for item in group if item.archive}
        state=threading.local()
        lock=threading.Lock()
        def build(job):
            n,sha,group,item,final=job
            if final in reused:
                row=reused[final]
                return n,sha,group,final,row["issues"],row["changed"],row["hash"]
            dest=temporary(final)
            with zip_locks.get(item.archive,nullcontext()),copying.track(item.info.file_size,finish=False):
                copy(item,final)
            issues={msg for i in group for msg in i.issues}
            if len({i.ext for i in group})>1: issues.add("multiple extensions")
            if not any(i.metadata for i in group) and not any(isinstance(i.info,Local) for i in group): issues.add("no matched JSON")
            date,gps=values(group,issues)
            # The streamed write is hashed above. Read back before any possible edit.
            # Unedited copies get a full read-back in verify().
            if item.ext in EDIT and (date or (gps and embed_gps)):
                require(hashed(dest)==sha,"Output copy failed "+dest.name)
            if item.ext in EDIT and not hasattr(state,"exif"):
                with lock: state.exif=stack.enter_context(Exif())
            changed=repair(getattr(state,"exif",None),dest,date,gps if embed_gps else None,issues)

            local_times={i.info.stamp[3] for i in group if isinstance(i.info,Local)}
            if not changed and len(local_times)==1:
                try:
                    mtime=next(iter(local_times))
                    os.utime(dest,ns=(mtime,mtime))
                except (OSError,OverflowError): issues.add("file modification time unavailable")
            if len(local_times)>1: issues.add("different file modification times")
            return n,sha,group,final,issues,changed,hashed(dest) if changed else sha
        with closing(ordered(build,jobs(),workers)) as results:
            for n,sha,group,dest,issues,changed,out_hash in results:
                if dest not in reused:
                    install(dest,sha,out_hash,issues,changed)
                    copying.add(files=1)
                expected[dest]=out_hash
                edits+=bool(changed)
                if issues:
                    flagged+=1
                    print(dest.name," | ".join(sorted(issues)),file=review)
                print(json.dumps(dict(file=dest.name,sources=[i.source for i in group],sha256=sha,
                    output_sha256=expected[dest],changes=changed,review=sorted(issues))),file=index)
                if not copying.live and n%100==0: print(n,"of",len(groups),flush=True)
        require(len(expected)==len(groups)+len(other),"Entry count mismatch")
        summary=(f"{total} media entries, {len(groups)} distinct media files, {total-len(groups)} duplicate copies omitted.\n"
            f"{edits} files updated. {flagged} media files flagged. {unmatched} unmatched JSON records. {len(other)} other/empty files in Unclassified.\n"
            "Read Review.txt before uploading. Keep all original sources and a second backup. Checksums do not establish completeness or playability.")
    with (work/"Files.jsonl").open(encoding="utf8") as f:
        for sha,group in groups.items():
            row=load_record(f.readline())
            require(row["sha256"]==sha and row["sources"]==[i.source for i in group],"Missing source mapping")
        require(not f.readline(),"Unexpected source mapping")
    with (work/"Metadata.jsonl").open(encoding="utf8") as f:
        for source,data,sha,status in links:
            require(load_record(f.readline())==dict(source=source,data=data,sha256=sha,status=status),"Metadata index mismatch")
        require(not f.readline(),"Unexpected metadata entries")
    require(load_record((work/"Inputs.json").read_bytes())==inventory,"Input report mismatch")
    (work/"Summary.txt").write_text(summary,encoding="utf8")
    checks={p.relative_to(work).as_posix():sha for p,sha in expected.items()}
    for name in ("Summary.txt","Files.jsonl","Metadata.jsonl","Review.txt","Inputs.json"):
        checks[name]=hashed(work/name)
    (work/"Checksums.json").write_text(json.dumps(checks,indent=2))
    print("Rechecking outputs and all original inputs…",flush=True)
    verify(work,workers,overall,output_size)
    require(before==snapshots(zipsets()) and extra==locals_now(),"Input set changed during merge")
    def recheck_zip(pair):
        (path,_,length,_),info=pair
        with originals.track(length):
            require(hashed(path)==info["sha256"],"ZIP contents changed during merge")
    def recheck_local(pair):
        entry,info=pair
        with originals.track(entry.file_size),entry.open() as f:
            require(digest(f)==info["sha256"],"Local contents changed "+str(entry.path))
    locals_list=(e for base,files in extra.values() for e in files)
    count=len(before)+sum(len(files) for _,files in extra.values())
    with Progress("Originals",count,length,overall=overall) as originals:
        for _ in ordered(recheck_zip,zip(before,inventory),workers): pass
        for _ in ordered(recheck_local,zip(locals_list,inventory[local_index:]),workers): pass
    require(before==snapshots(zipsets()) and extra==locals_now(),"Input set changed during verification")
    stage.rmdir()
    if journal:
        journal.check_marker(work)
        journal.put("verified",hashed(work/"Checksums.json"))
    target=work.with_name("Merged-"+work.name.split("-",1)[1])
    require(not os.path.lexists(target),"Destination already exists")
    work.rename(target)
    (target/".nomedia").unlink()
    overall.complete()
    print(summary,"\n",target)
    return target

def choose(prompt):
    result=subprocess.run(["osascript","-e",'POSIX path of (choose folder with prompt "'+prompt+'")'],capture_output=True,text=True)
    if result.returncode: sys.exit("Cancelled")
    return Path(result.stdout.rstrip("\n"))

def select_sources():
    archives,local=[],[]
    while True:
        action=input("Add [T]akeout folder, [F]older of photos, individual [P]hotos, or [D]one: ").strip().lower()
        if action=="d" and (archives or local): return archives,local
        if action=="t": archives.append(choose("Select one account’s folder of numbered Takeout ZIPs"))
        elif action=="f": local.append(choose("Choose a photo folder including all its subfolders"))
        elif action=="p":
            script='set picks to choose file with prompt "Select photos or videos" with multiple selections allowed'
            result=subprocess.run(["osascript","-e",script,"-e","set paths to \"\"","-e","repeat with p in picks","-e","set paths to paths & POSIX path of p & (ASCII character 0)","-e","end repeat","-e","return paths"],capture_output=True)
            if result.returncode: sys.exit("Cancelled")
            paths=result.stdout.rstrip(b"\n").split(b"\0")
            require(paths[-1]==b"" and len(paths)>1,"Incomplete file selection")
            local.extend(Path(os.fsdecode(p)) for p in paths[:-1])
        else: continue
        print(len(archives),"Takeouts and",len(local),"local selections.")

def new_spec():
    workers=3
    if len(sys.argv)==1:
        archives,local=select_sources()
        parent=choose("Choose an output folder outside every input")
    elif len(sys.argv)==4 and not sys.argv[1].startswith("-"):
        a,b,parent=map(Path,sys.argv[1:])
        archives,local=[a,b],[]
    else:
        parser=argparse.ArgumentParser()
        parser.add_argument("--takeout",action="append",type=Path,default=[])
        parser.add_argument("--add",action="append",type=Path,default=[])
        parser.add_argument("--workers",type=int,default=3)
        parser.add_argument("--out",type=Path,required=True)
        opts=parser.parse_args()
        workers=opts.workers
        archives,local,parent=opts.takeout,opts.add,opts.out
    counts=tuple(int(input(f"ZIP count listed by Takeout for {p}? ")) for p in archives)
    gps=input("Type GPS to embed missing locations in shareable files, or Return to keep them only in JSON. ").strip()=="GPS"
    return dict(takeouts=[str(p.absolute()) for p in archives],
                selections=[str(p.absolute()) for p in local],parent=str(parent.absolute()),
                counts=list(counts),embed_gps=gps,workers=workers)

def continue_job(journal,confirm):
    spec=journal.job["spec"]
    work,target=journal.folders()
    if os.path.lexists(target):
        # Crash after publishing the folder but before retiring the journal.
        require(not os.path.lexists(work) and not target.is_symlink(),"Ambiguous destination")
        expected=journal.get("verified")
        require(expected and hashed(target/"Checksums.json")==expected,"Unexpected published output")
        verify(target)
        if os.path.lexists(target/".nomedia"):
            journal.check_marker(target)
            (target/".nomedia").unlink()
        print("Already completed and rechecked",target)
        return target
    if journal.get("created"):
        journal.check_marker(work)
    return merge_sources(**spec,confirm=confirm,journal=journal)

def launcher(base):
    with resume.locked(base) as db:
        if resume.safe_file(db):
            try:
                with closing(resume.Journal(db)) as current:
                    spec=current.job["spec"]
            except Exception as exc:
                if len(sys.argv)>1: raise
                print("Cannot read the checkpoint:",exc)
                if input("Type NEW to set it aside without deleting the output, or Return to quit: ").strip()!="NEW":
                    return
                resume.retire(db,keep=True)
        if db.exists():
            print("Unfinished merge:",spec["parent"])
            print("Takeouts:",len(spec["takeouts"]),"Local selections:",len(spec["selections"]),
                  "GPS restoration:",spec["embed_gps"])
            if len(sys.argv)>1:
                raise ValueError("Reopen Merge Takeouts.command without arguments to continue the pending merge.")
            action=input("Return to resume, NEW to set this job aside, or Q to quit: ").strip().upper()
            if action not in ("","NEW"): return
            if action=="NEW": resume.retire(db,keep=True)
        fresh=not db.exists()
        if fresh: spec=new_spec()
        with closing(resume.Journal(db)) as journal:
            if fresh: journal.start(spec)
            result=continue_job(journal,lambda:input("Type MERGE to build the library, or press Return to stop. ").strip()=="MERGE")
        # Returning without confirmation cancels a preview. Errors retain progress.
        resume.retire(db)
        return result

def main():
    if sys.argv[1:2]==["--verify"]:
        verify(Path(sys.argv[2]) if len(sys.argv)>2 else choose("Choose the Merged folder"))
        return
    launcher(resume.STATE)

if __name__=="__main__":
    try: main()
    except (Exception,KeyboardInterrupt) as e:
        sys.exit(f"Stopped. Leave Incomplete folders in place. Reopen the merger after reconnecting the original drives. {e}")
