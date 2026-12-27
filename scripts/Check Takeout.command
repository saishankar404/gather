#!/usr/bin/python3
import json, hashlib, sys, subprocess, zipfile
from pathlib import Path
def choose(prompt):
    result=subprocess.run(['osascript','-e','POSIX path of (choose folder with prompt "'+prompt+'")'],capture_output=True,text=True)
    if result.returncode: sys.exit(1)
    return Path(result.stdout.rstrip('\n'))
def check(root,copy=None):
    parts=sorted(p for p in root.iterdir() if p.is_file() and p.suffix.lower()=='.zip')
    if not parts: sys.exit('No ZIP files at this folder level.')
    total=count=records=dates=gps=people=unreadable=0
    for part in parts:
        print('Testing',part.name,flush=True)
        with zipfile.ZipFile(part) as z:
            bad=z.testzip()
            if bad: sys.exit('Failed integrity check in '+part.name+' for '+bad)
            files=[f for f in z.infolist() if not f.is_dir()]
            for entry in files:
                if not entry.filename.lower().endswith('.json'): continue
                if entry.file_size>8*1024*1024:
                    unreadable+=1
                    continue
                try:
                    data=json.loads(z.read(entry))
                except (ValueError,UnicodeError):
                    unreadable+=1
                    continue
                if not isinstance(data,dict) or not any(k in data for k in ('photoTakenTime','geoDataExif','people','googlePhotosOrigin')): continue
                records+=1
                taken=data.get('photoTakenTime')
                if isinstance(taken,dict) and str(taken.get('timestamp','')).lstrip('-').isdigit(): dates+=1
                for key in ('geoData','geoDataExif'):
                    geo=data.get(key)
                    if not isinstance(geo,dict): continue
                    lat,lon=geo.get('latitude'),geo.get('longitude')
                    if isinstance(lat,(float,int)) and isinstance(lon,(float,int)) and -90<=lat<=90 and -180<=lon<=180 and (lat or lon):
                        gps+=1
                        break
                names=data.get('people')
                if isinstance(names,list) and any(isinstance(x,dict) and x.get('name') for x in names): people+=1
            total+=sum(f.file_size for f in files)
            count+=len(files)
        if copy:
            other=copy/part.name
            if not other.is_file() or part.samefile(other): sys.exit('Missing or identical path for second copy of '+part.name)
            def digest(p):
                h=hashlib.sha256()
                with p.open('rb') as f:
                    for chunk in iter(lambda:f.read(4*1024*1024),b''): h.update(chunk)
                return h.digest()
            if digest(part)!=digest(other): sys.exit('Copy differs for '+part.name)
    print('%d ZIPs passed. %d entries including metadata and possible duplicates. %.2f GB before extraction, %.2f GB extracted.'%(len(parts),count,sum(p.stat().st_size for p in parts)/1e9,total/1e9))
    print('Recognized media JSON records',records,'| capture timestamps',dates,'| nonzero coordinates',gps,'| named people',people,'| skipped JSON',unreadable)
    print('These are counts of records, not unique photos. Embedded camera metadata is separate. Names cannot restore face groups.')
    if copy: print('The same named ZIPs match byte for byte. Confirm they are on independent drives.')
    print('This cannot detect missing parts. Compare with the Takeout download list and inspect your photos before deleting anything.')
if __name__=='__main__':
    if len(sys.argv)>1: check(*map(Path,sys.argv[1:]))
    else:
        root=choose('Choose the folder containing only the ZIPs from one Takeout export')
        compare=input('Also compare with a second drive? [y/N] ').lower()=='y'
        check(root,choose('Choose the folder with the backup ZIP copies') if compare else None)
