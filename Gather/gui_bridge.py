"""One request per worker. Only an unapproved preview waits for another line."""
import sys, json, os, signal, subprocess, threading
from pathlib import Path
from contextlib import closing

wire, sys.stdout = sys.stdout, sys.stderr
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
ROOT = Path(__file__).resolve().parents[1]
if (ROOT / "engine").is_dir():
    sys.path.insert(0, str(ROOT / "engine"))
import merge, resume, progress

write_lock = threading.Lock()

def emit(event, **fields):
    with write_lock:
        print(json.dumps(dict(event=event, **fields), allow_nan=False), file=wire, flush=True)

def receive():
    line = sys.stdin.readline()
    if not line:
        raise EOFError("Gather disconnected")
    return json.loads(line)

def approve():
    emit("preview")
    action = receive()["action"]
    merge.require(action in ("MERGE", "cancel"), "Unexpected preview response")
    return action == "MERGE"

def handle(req):
    action = req["action"]
    if action == "verify":
        merge.verify(Path(req["path"]))
        return dict(event="verified", path=req["path"])
    with resume.locked(resume.STATE) as db:
        exists = resume.safe_file(db)
        if exists:
            stat = db.stat()
            identity = f"{stat.st_dev}-{stat.st_ino}-{stat.st_birthtime}"
        if action == "inspect":
            if not exists:
                return dict(event="ready")
            try:
                with closing(resume.Journal(db)) as j:
                    return dict(event="checkpoint", identity=identity, spec=j.job["spec"],
                                approved=bool(j.get("approved")))
            except Exception as e:
                return dict(event="checkpoint", identity=identity, message=str(e))
        if action in ("resume", "abandon"):
            merge.require(exists and identity == req["identity"], "Checkpoint changed. Reopen Gather.")
            if action == "abandon":
                resume.retire(db, keep=True)
                return dict(event="ready")
        else:
            merge.require(action == "start" and not exists, "Check for an unfinished job first.")
        with closing(resume.Journal(db)) as j:
            if not exists:
                j.start(req["spec"])
            target = merge.continue_job(j, approve)
        resume.retire(db)
        if not target:
            return dict(event="ready")
        flagged = size = unique = 0
        with (target/"Files.jsonl").open(encoding="utf8") as rows:
            for line in rows:
                row = json.loads(line)
                size += (target/"Library"/row["file"]).stat().st_size
                flagged += bool(row["review"])
                unique += 1
        return dict(event="complete", path=str(target), unique=unique, size=size, flagged=flagged)

if __name__ == "__main__":
    try:
        signal.signal(signal.SIGINT, signal.default_int_handler)
        signal.pthread_sigmask(signal.SIG_UNBLOCK, {signal.SIGINT})
        if sys.argv[1:] == ["--standalone"]:
            resources = Path(__file__).resolve().parents[1]
            merge.TOOL = str(resources / "ExifTool" / "exiftool")
            support = Path.home() / "Library" / "Application Support" / "Gather"
            support.mkdir(parents=True, exist_ok=True, mode=0o700)
            resume.STATE = support / ".merge-state"
        request = receive()
        if request["action"] in ("start", "resume", "verify"):
            subprocess.Popen(["/usr/bin/caffeinate", "-i", "-w", str(os.getpid())],
                             stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL)
        progress.observer = emit
        emit(**handle(request))
    except (Exception, KeyboardInterrupt) as exc:
        emit("error", message="Interrupted. Keep unfinished files in place." if isinstance(exc, KeyboardInterrupt)
             else str(exc) or type(exc).__name__)
        sys.exit(1)
