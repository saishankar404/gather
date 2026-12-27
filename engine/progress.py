"""Terminal progress, no file reads, and no timers in non-interactive runs."""
from collections import deque
from contextlib import contextmanager
import math
import shutil
import sys
import threading
import time

_active=threading.local()
# Optional process-local observer for the single-job GUI worker.
observer=None


def advance(n):
    """Credit a logical data block only inside an explicitly metered operation."""
    callback=getattr(_active,"callback",None)
    if callback is not None:
        callback(n)


def duration(seconds):
    n=max(1,math.ceil(seconds))
    if n<60: return f"{n}s"
    if n<3600: return f"{n//60}m{n%60:02}s"
    return f"{n//3600}h{n%3600//60:02}m"


def interactive(stream):
    try:
        return bool(stream and not getattr(stream,"closed",False) and stream.isatty())
    except (AttributeError,OSError,ValueError):
        return False


class Overall:
    """One coordinator and at most one phase renderer active at a time."""
    def __init__(self,source,extra=0,stream=None):
        self.stream=sys.stderr if stream is None else stream
        self.source=source
        # Until deduplication, estimate one input-sized pass each for scanning,
        # building, verifying the output and rechecking the originals.
        self.total=4*source+extra
        self.finished=self.measured=self.seconds=0
        self.floor=0

    def plan(self,output,recovery=False):
        # Preserve the displayed scan fraction when replacing initial estimates.
        self.total=self.finished+self.source+output*(3 if recovery else 2)

    def row(self,bar,width,status):
        used,rate,elapsed=bar.reading
        left=max(0,self.total-self.finished-used)
        fraction=(self.finished+used)/max(1,self.total)
        self.floor=min(99,max(self.floor,int(100*fraction)))
        # Exclude preview pauses and previously verified files from timing.
        active=self.seconds+elapsed
        pace=(self.measured+used-bar.credit)/active if active>=1 else 0
        eta="--"
        if status!="stopped" and left and pace and (rate!=0 or status=="done"):
            current=bar.size-used
            eta=duration(current/(rate or pace)+(left-current)/pace)
        self.eta=eta
        return self.format(width,self.floor,eta)

    @staticmethod
    def format(width,pct,eta):
        end=f" {pct:3d}%  ETA {eta}"
        length=min(20,width-len(end)-10)
        fill=length*pct//100
        meter=" ["+"#"*fill+"-"*(length-fill)+"]" if length>=4 else ""
        return ("Overall"+meter+end)[:max(0,width)]

    def complete(self):
        if interactive(self.stream):
            try:
                width=shutil.get_terminal_size((100,24)).columns-1
                self.stream.write(self.format(width,100,"0s")+"\n")
                self.stream.flush()
            except (OSError,ValueError):
                pass


class Progress:
    def __init__(self,label,files,size,*,done=0,credited=0,stream=None,clock=time.monotonic,overall=None,estimate=None):
        self.label=label
        self.overall=overall
        self.estimate=estimate
        self.credit=credited
        self.redraw=False
        if overall is not None and stream is None: stream=overall.stream
        self.stream=sys.stderr if stream is None else stream
        self.live=(observer is not None or interactive(self.stream)) and files>0
        self.clock=clock
        self.files,self.size=files,size
        self.done,self.used=done,credited
        self.samples=deque()
        self.lock=threading.Lock()
        self.stop=threading.Event()
        self.thread=None

    def __enter__(self):
        if self.live:
            self.start=self.clock()
            if self.overall and self.estimate is not None:
                # Expanded ZIP bytes also affect estimated build and output checks.
                passes=3 if self.label=="Scan ZIP" else 1
                self.overall.total+=passes*(self.size-self.estimate)
            self.draw()
            self.thread=threading.Thread(target=self.tick,daemon=True,name="merge-progress")
            self.thread.start()
        return self

    def tick(self):
        while not self.stop.wait(.25):
            self.draw()

    def __exit__(self,exc,*_):
        if self.thread:
            self.stop.set()
            self.thread.join()
            self.draw("stopped" if exc else "done")
            if self.overall and not exc:
                self.overall.finished+=self.size
                self.overall.measured+=self.size-self.credit
                self.overall.seconds+=self.clock()-self.start

    def add(self,n=0,files=0):
        with self.lock:
            self.used+=n
            self.done+=files

    @contextmanager
    def track(self,size,*,finish=True):
        # The transfer code emits block sizes. Short reads, cached entries and
        # successful non-stream operations are reconciled once on normal return.
        if not self.live:
            yield
            return
        previous=getattr(_active,"callback",None)
        left=size
        def consume(n):
            nonlocal left
            delta=min(max(0,n),left)
            left-=delta
            self.add(delta)
        _active.callback=consume
        try:
            yield
            self.add(left,int(finish))
        finally:
            _active.callback=previous

    def line(self,width=100,status=""):
        now=self.clock()
        with self.lock:
            used=min(self.used,self.size)
            done=min(self.done,self.files)
        self.samples.append((now,used))
        while len(self.samples)>2 and now-self.samples[1][0]>=6:
            self.samples.popleft()
        first,initial=self.samples[0]
        elapsed=now-first
        rate=(used-initial)/elapsed if elapsed>=1 else None
        if self.overall or observer:
            self.reading=used,rate,now-self.start
        remaining=self.size-used
        fraction=used/self.size if self.size else done/max(1,self.files)
        fraction=min(fraction,1 if done==self.files and status!="stopped" else .999)
        if status=="done" and done==self.files: fraction=1
        speed="--" if rate is None else f"{rate/1e6:.1f}"
        eta=duration(remaining/rate) if rate and remaining else "--"
        if status=="done" and done==self.files: eta="0s"
        if status=="stopped": eta="--"
        gb=f"{remaining/1e9:.2f}" if remaining==0 or remaining>=1e7 else "<0.01"
        label=self.label if not status else f"{self.label} {status}"
        counts=f"{done:,}/{self.files:,}"
        details=f"{counts} files  {gb} GB left  {speed} MB/s  ETA {eta}"
        if len(label)+len(details)+14>width:
            details=f"{counts} files {gb} GB left {speed} MB/s ETA {eta}"
        if len(label)+len(details)+6>width:
            details=f"{counts} {gb}GB left {speed}MB/s ETA {eta}"
        self.fraction,self.eta=fraction,eta
        pct=f"{int(fraction*100):3d}%"
        length=min(20,width-len(label)-len(details)-len(pct)-5)
        if length>=4:
            fill=int(fraction*length)
            bar=" ["+"#"*fill+"-"*(length-fill)+"]"
        else: bar=""
        return f"{label}{bar} {pct} {details}"[:max(0,width)]

    def draw(self,status=""):
        try:
            width=shutil.get_terminal_size((100,24)).columns-1
            text=self.line(width,status)
            prefix="\r\033[2K"
            if self.overall:
                if self.redraw: prefix="\033[1A"+prefix
                prefix+=self.overall.row(self,width,status)+"\n\r\033[2K"
                self.redraw=True
            if observer:
                observer("progress",phase=self.label,done=self.done,files=self.files,
                         fraction=self.fraction,rate=self.reading[1],
                         percent=self.overall.floor if self.overall else int(self.fraction*100),
                         eta=self.overall.eta if self.overall else self.eta)
                return
            self.stream.write(prefix+text+("\n" if status else ""))
            self.stream.flush()
        except (OSError,ValueError):
            # Losing the display must not invalidate a verified copy.
            self.stop.set()
