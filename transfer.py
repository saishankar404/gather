"""Resume a staged copy from durable bytes. No per-block database commits."""
import hashlib
import os
import stat
import zipfile

from resume import check
from progress import advance

BLOCK = 1 * 1024 * 1024
SYNC = 256 * 1024 * 1024

def fingerprint(stream,size,known):
    """Record prefix hashes during the normal SHA pass. Compare a likely
    duplicate in this pass too. Prefix matches alone never establish equality."""
    from contextlib import ExitStack
    h=hashlib.sha256()
    marks=[]
    candidate=None
    total=0
    with ExitStack() as stack:
        while total<size:
            data=stream.read(min(BLOCK,size-total))
            check(len(data)==min(BLOCK,size-total),"Short read during scan")
            h.update(data)
            marks.append(h.hexdigest())
            if total==0:
                candidate=known.get((size,marks[0]))
                if candidate is not None:
                    compare=stack.enter_context(candidate.read())
            if candidate is not None and compare.read(len(data))!=data:
                candidate=None
            total+=len(data)
            advance(len(data))
        check(not stream.read(1),"Source size changed")
        if candidate is not None:
            check(not compare.read(1),"Duplicate size changed")
    return h.hexdigest(),marks,candidate


class Reader:
    """Read local, stored or compressed members, without unbounded ZIP seek buffers."""
    def __init__(self, item, stream):
        self.stream = stream
        self.pos = 0
        self.direct = None
        if item.archive is not None:
            info = item.info
            # zipfile.open validated the header. Scan checked CRC, and the archive
            # lock excludes cursor races. Use pread only for plain stored bytes.
            start = getattr(stream, "_orig_compress_start", None)
            if (info.compress_type == zipfile.ZIP_STORED and not info.flag_bits & 1
                    and info.compress_size == info.file_size and isinstance(start,int)
                    and start > info.header_offset and hasattr(os, "pread")):
                self.direct = (item.archive.fp.fileno(), start)

    def read(self, offset, size):
        if self.direct is not None and offset != self.pos:
            fd,start = self.direct
            data = os.pread(fd,size,start+offset)
        else:
            if self.pos != offset:
                if isinstance(self.stream,zipfile.ZipExtFile):
                    check(self.pos <= offset, "Unexpected backward seek")
                    while self.pos < offset:
                        chunk=self.stream.read(min(BLOCK,offset-self.pos))
                        check(chunk,"Truncated compressed member")
                        self.pos+=len(chunk)
                else:
                    check(self.stream.seek(offset)==offset,"Seek failed")
                    self.pos=offset
            data=self.stream.read(size)
            self.pos+=len(data)
        check(len(data)==size,"Short source read")
        return data


def write_all(f, data):
    view=memoryview(data)
    while view:
        n=f.write(view)
        check(n and 0<n<=len(view),"Short write to staging file")
        view=view[n:]


def first_difference(left,right):
    lo,hi=0,len(left)
    while lo<hi:
        mid=(lo+hi+1)//2
        if left[:mid]==right[:mid]: lo=mid
        else: hi=mid-1
    return lo


def resume_copy(item,path):
    """Use the existing file length as a hint only. Recheck even the last byte."""
    size=item.info.file_size
    fd=os.open(path,os.O_RDWR|os.O_CREAT|os.O_NOFOLLOW|os.O_NONBLOCK,0o600)
    with os.fdopen(fd,'r+b',buffering=0) as out, item.read() as src:
        st=os.fstat(out.fileno())
        check(stat.S_ISREG(st.st_mode) and st.st_nlink==1,"Unsafe staging file")
        available=min(st.st_size,size)
        h=hashlib.sha256()
        reader=Reader(item,src)
        written=dirty=0
        marks=item.prefixes
        for i,offset in enumerate(range(0,size,BLOCK)):
            length=min(BLOCK,size-offset)
            present=max(0,min(length,available-offset))
            saved=b""
            if present:
                out.seek(offset)
                saved=out.read(present)
                check(len(saved)==present,"Short read in partial file")
                if present==length:
                    mark=item.sha if offset+length==size else (marks[i] if i<len(marks) else None)
                    if mark:
                        probe=h.copy()
                        probe.update(saved)
                        if probe.hexdigest()==mark:
                            h=probe
                            advance(length)
                            continue
            data=reader.read(offset,length)
            h.update(data)
            if i<len(marks):
                check(h.hexdigest()==marks[i],"Source differs from original scan")
            skip=first_difference(saved,data) if saved else 0
            if skip<length:
                out.seek(offset+skip)
                write_all(out,memoryview(data)[skip:])
                written+=length-skip
                dirty+=length-skip
                if dirty>=SYNC:
                    os.fsync(out.fileno())
                    dirty=0
            advance(length)
        check(h.hexdigest()==item.sha,"Resumed copy differs from original scan")
        if st.st_size>size: out.truncate(size)
        if dirty or st.st_size>size: os.fsync(out.fileno())
        check(os.fstat(out.fileno()).st_size==size,"Wrong staged length")
    return written

class ArchiveReader:
    """Accumulate an exact raw archive hash while zipfile scans the members.
    Hash only contiguous raw bytes. Cover skipped ranges via positional reads.
    The separate end-of-job hash still checks the complete original file.
    """
    def __init__(self,stream):
        self.stream=stream
        self.seek=stream.seek
        self.tell=stream.tell
        self.seekable=stream.seekable
        self.fileno=stream.fileno
        self.name=stream.name
        self.size=os.fstat(self.fileno()).st_size
        self.pos=0
        self.h=hashlib.sha256()
        self.scanning=False
        self.gap_bytes=0

    def fill(self,end):
        check(end<=self.size,"Read beyond archive")
        while self.pos<end:
            data=os.pread(self.fileno(),min(BLOCK,end-self.pos),self.pos)
            check(data,"Archive truncated during fingerprint")
            self.h.update(data)
            self.pos+=len(data)
            self.gap_bytes+=len(data)

    def read(self,n=-1):
        if not self.scanning:
            return self.stream.read(n)
        start=self.tell()
        data=self.stream.read(n)
        if start+len(data)>self.pos:
            self.fill(start)
            self.h.update(memoryview(data)[self.pos-start:])
            self.pos=start+len(data)
        return data

    def finish(self):
        self.scanning=False
        self.fill(self.size)
        return self.h.hexdigest()
