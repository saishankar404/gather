"""Exercise the GUI worker without opening or locking a user's checkout."""
import json
from pathlib import Path
import shutil
import subprocess
import tempfile
import zipfile


def main():
    source = Path(__file__).resolve().parents[1]
    with tempfile.TemporaryDirectory() as temp:
        root = Path(temp).resolve()
        for name in ("Gather", "Export", "Output"):
            (root / name).mkdir()
        for name in ("merge", "resume", "progress", "local_inputs", "transfer", "Gather/gui_bridge"):
            shutil.copyfile((source / "engine" / (name + ".py")) if (source / "engine" / (name + ".py")).exists() else (source / (name + ".py")), root / (name + ".py"))

        def run(request, reply=None):
            lines = [json.dumps(request)]
            if reply:
                lines.append(json.dumps({"action": reply}))
            proc = subprocess.run(
                ["/usr/bin/python3", "-I", "-B", "Gather/gui_bridge.py"],
                cwd=root, input="\n".join(lines) + "\n", text=True,
                capture_output=True, timeout=60
            )
            events = [json.loads(line) for line in proc.stdout.splitlines()]
            if proc.returncode or not events:
                raise RuntimeError(proc.stderr, events[-1:])
            return events

        photo = root / "Blue.jpg"
        subprocess.run(["ffmpeg", "-loglevel", "error", "-f", "lavfi", "-i",
                        "color=c=blue:s=128x128", "-frames:v", "1", str(photo)], check=True)
        original = photo.read_bytes()
        with zipfile.ZipFile(root / "Export/takeout-001.zip", "w") as archive:
            archive.writestr("Duplicate.jpg", original)
        request = dict(action="start", spec=dict(
            takeouts=[str(root / "Export")], selections=[str(photo)], counts=[1],
            parent=str(root / "Output"), embed_gps=False, workers=3))
        cancelled = run(request, "cancel")
        assert any(e["event"] == "preview" for e in cancelled)
        assert cancelled[-1]["event"] == "ready" and not list((root / "Output").iterdir())
        events = run(request, "MERGE")
        inventory = next(e for e in events if e["event"] == "inventory")
        assert inventory["unique"] == inventory["duplicates"] == 1
        assert {"Merge", "Verify", "Originals"} <= {e.get("phase") for e in events}
        result = events[-1]
        assert result["event"] == "complete"
        target = Path(result["path"])
        assert target.parent == root / "Output" and target.name.startswith("Merged-")
        assert [f.read_bytes() for f in (target / "Library").iterdir()] == [original]
        assert photo.read_bytes() == original
        assert run(dict(action="verify", path=str(target)))[-1]["event"] == "verified"
        assert run(dict(action="inspect"))[-1]["event"] == "ready"
        print("Gather smoke test passed")


if __name__ == "__main__":
    main()
