"""Read-only, explicit selections for the photo merger. No volume discovery."""
from dataclasses import dataclass
import os
from pathlib import Path
import stat


def check(ok, message):
    if not ok:
        raise ValueError(message)


def canonical(p):
    p = Path(p).absolute()
    check(not p.is_symlink(), f"Select the original, not a link: {p}")
    return p.resolve(strict=True)


def inside(path, folder):
    return path == folder or folder in path.parents or any(
        parent.samefile(folder) for parent in (path, *path.parents)
    )


def signature(s):
    return (s.st_dev, s.st_ino, s.st_size, s.st_mtime_ns, s.st_ctime_ns)


@dataclass(frozen=True)
class Local:
    path: Path
    filename: str
    stamp: tuple

    @property
    def file_size(self):
        return self.stamp[2]

    def open(self):
        fd = os.open(self.path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
        try:
            st = os.fstat(fd)
            check(stat.S_ISREG(st.st_mode) and signature(st) == self.stamp,
                  f"Source changed: {self.path}")
            return os.fdopen(fd, "rb")
        except BaseException:
            os.close(fd)
            raise


def walk(path):
    # scandir propagates errors instead of silently skipping inaccessible folders.
    stack = [path]
    while stack:
        p = stack.pop()
        mode = p.lstat().st_mode
        check(not stat.S_ISLNK(mode), f"Link inside selection: {p}")
        check(not p.name.lower().endswith((".crdownload",".part",".download",".tmp",".icloud")),
              f"Unfinished download: {p}")
        if stat.S_ISDIR(mode):
            check(not (p.name.startswith("Incomplete-") and (p/".nomedia").exists()),
                  f"Unfinished merge inside selection: {p}")
            check(not p.name.lower().endswith((".photoslibrary",".photolibrary")),
                  f"Export originals from Photos first: {p}")
            with os.scandir(p) as directory:
                children = sorted((Path(e.path) for e in directory), reverse=True)
            check(not any(x.name == "Checksums.json" for x in children) or not (p/"Library").exists(),
                  f"Previous merge inside selection: {p}")
            stack.extend(children)
            continue
        check(stat.S_ISREG(mode), f"Non-regular file: {p}")
        if p.name == ".DS_Store" or p.name.startswith("._"):
            # Only skip real AppleDouble headers, never an ordinary ._photo.jpg.
            if p.name == ".DS_Store":
                continue
            with p.open("rb") as f:
                if f.read(4) == b"\x00\x05\x16\x07":
                    continue
        check(p.suffix.lower() != ".zip", f"ZIP in ordinary photo selection. Select Takeout ZIP folders separately: {p}")
        yield p


def collect(selections, archives, output):
    roots = sorted(set(map(canonical, selections)), key=lambda p: (len(p.parts),str(p)))
    folders = []
    singles = {}
    for root in roots:
        check(not any(inside(root,z) or inside(z,root) for z in archives),
              f"Photo selection overlaps a Takeout folder: {root}")
        if any(inside(root,folder) for folder in folders):
            continue
        if root.is_dir():
            check(not inside(output,root), "Choose output outside every photo folder")
            folders.append(root)
        else:
            singles.setdefault(root.parent,[]).append(root)
    extra = {}
    for n,(base,roots) in enumerate([(p,[p]) for p in folders]+list(singles.items()),1):
        files = [Local(p,p.relative_to(base).as_posix(),signature(p.lstat())) for r in roots for p in walk(r)]
        check(files, f"Empty photo selection: {base}")
        extra[f"Local{n}"] = (base,files)
    return extra
