"""Mac-local journal. Only the launcher creates persistent sessions."""
from contextlib import contextmanager
import fcntl
import hashlib
import json
import os
from pathlib import Path
import secrets
import sqlite3
import stat
import time

STATE = Path(__file__).resolve().parent / ".merge-state"
VERSION = 1

def check(ok, msg):
    if not ok:
        raise ValueError(msg)

def encode(data):
    return json.dumps(data, sort_keys=True, separators=(",",":"), allow_nan=False)

def checksum(key, value):
    return hashlib.sha256((key+"\0"+value).encode()).hexdigest()

def safe_file(path):
    try:
        st=path.lstat()
    except FileNotFoundError:
        return False
    check(stat.S_ISREG(st.st_mode) and st.st_nlink==1, f"Unexpected link or special file: {path}")
    return True

def directory(path):
    path.mkdir(exist_ok=True,mode=0o700)
    check(stat.S_ISDIR(path.lstat().st_mode),f"Unsafe directory: {path}")

class Journal:
    def __init__(self,path):
        self.path=path
        existed=safe_file(path)
        self.db=sqlite3.connect(path)
        try:
            self.db.execute("pragma journal_mode=WAL")
            self.db.execute("pragma synchronous=FULL")
            self.db.execute("create table if not exists state (key text primary key, data text, digest text)")
            if existed:
                check(self.db.execute("pragma quick_check").fetchall()==[("ok",)],"Damaged checkpoint database")
            self.job=self.get("job")
            if existed: check(self.job and self.job["version"]==VERSION,"Incomplete or incompatible checkpoint")
            self.last=time.monotonic()
            self.pending=0
        except BaseException:
            self.db.close()
            raise

    def get(self,key):
        row=self.db.execute("select data,digest from state where key=?",(key,)).fetchone()
        if not row: return None
        text,expected=row
        check(checksum(key,text)==expected,"Damaged checkpoint record. Keep the incomplete folder for review.")
        return json.loads(text)

    def put(self,key,data,immediate=True):
        text=encode(data)
        self.db.execute("insert or replace into state values(?,?,?)",(key,text,checksum(key,text)))
        self.pending+=1
        if immediate or self.pending>=64 or time.monotonic()-self.last>2:
            self.flush()

    def flush(self):
        self.db.commit()
        self.pending=0
        self.last=time.monotonic()

    def start(self,spec):
        check(not self.job,"Unfinished job already present")
        self.job=dict(version=VERSION,token=secrets.token_hex(16),spec=spec)
        self.put("job",self.job)

    def bind(self,key,data):
        value=hashlib.sha256(encode(data).encode()).hexdigest()
        old=self.get(key)
        if old is None: self.put(key,value)
        else: check(old==value, f"Inputs changed since checkpoint ({key}). Reconnect the original sources or start a new merge.")

    def folders(self):
        parent=Path(self.job["spec"]["parent"])
        token=self.job["token"]
        return parent/("Incomplete-"+token),parent/("Merged-"+token)

    def check_marker(self,root):
        check(stat.S_ISDIR(root.lstat().st_mode),"Unexpected checkpoint folder")
        marker=root/".nomedia"
        check(safe_file(marker) and marker.read_text()==self.job["token"],"Wrong or missing merge marker. Check the destination.")

    def workdir(self):
        work,target=self.folders()
        check(not os.path.lexists(target),"Destination already exists")
        if not os.path.lexists(work):
            check(not self.get("created"),"Incomplete folder missing. Reconnect the original destination.")
            work.mkdir(mode=0o700)
        check(stat.S_ISDIR(work.lstat().st_mode),"Unexpected work directory")
        if not self.get("created") and not any(work.iterdir()):
            with (work/".nomedia").open("x") as f:
                f.write(self.job["token"])
                f.flush()
                os.fsync(f.fileno())
        self.check_marker(work)
        if not self.get("created"): self.put("created",True)
        return work

    def close(self):
        self.db.close()

@contextmanager
def locked(base):
    directory(base)
    fd=os.open(base/"lock",os.O_CREAT|os.O_RDWR|os.O_NOFOLLOW,0o600)
    try:
        try: fcntl.flock(fd,fcntl.LOCK_EX|fcntl.LOCK_NB)
        except BlockingIOError: raise ValueError("Another merge is already running") from None
        yield base/"current.sqlite"
    finally:
        os.close(fd)

def retire(path,keep=False):
    # Called only after the final database connection closes. Never remove a merge folder.
    suffix=".paused-"+secrets.token_hex(8)
    for tail in ("-wal","-shm",""):
        part=Path(str(path)+tail)
        if safe_file(part):
            if keep: part.rename(Path(str(path)+suffix+tail))
            else: part.unlink()
