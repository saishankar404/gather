"""Audit a mounted Gather.app with the macOS command line tools."""
import os
import plistlib
import re
import subprocess
import sys
from pathlib import Path


def output(*args):
    return subprocess.check_output(args, text=True)


app = Path(sys.argv[1]).resolve()
contents = app / "Contents"
info = plistlib.loads((contents / "Info.plist").read_bytes())
if info["LSMinimumSystemVersion"] != "13.0":
    raise ValueError("Unexpected deployment target")
subprocess.run(["codesign", "--verify", "--deep", "--strict", app], check=True)
# Use NUL-delimited paths so spaces and colons in the mount path are safe.
paths = subprocess.check_output(["find", contents, "-type", "f", "-print0"]).split(b"\0")
binaries = set()
for raw in filter(None, paths):
    path = Path(os.fsdecode(raw))
    with path.open("rb") as stream:
        magic = stream.read(4)
    if magic.hex() in {"cafebabe", "cafebabf", "cffaedfe", "cefaedfe", "feedfacf", "feedface"}:
        binaries.add(path)
runtime = contents / "Resources/runtime"
required = {contents / "MacOS/Gather", runtime / "Python", runtime / "bin/python3"}
extensions = set(runtime.rglob("*.so"))
if not (required | extensions) <= binaries or not extensions:
    raise ValueError("Missing runtime or executable")
for arch in ("arm64", "x86_64"):
    dependencies = set()
    for binary in sorted(binaries):
        commands = output("otool", "-arch", arch, "-l", binary)
        minimum = re.search(r"LC_BUILD_VERSION\s+cmdsize \d+\s+platform (?:1|macos)\s+minos ([\d.]+)", commands, re.I)
        if not minimum:
            minimum = re.search(r"LC_VERSION_MIN_MACOSX\s+cmdsize \d+\s+version ([\d.]+)", commands)
        if not minimum or tuple(map(int, minimum[1].split("."))) > (13, 0, 0):
            raise ValueError((arch, binary, minimum))
        print(arch, binary.name, minimum[1])
        for dep in re.findall(r"cmd LC_(?:LOAD(?:_WEAK)?|REEXPORT)_DYLIB\s+cmdsize \d+\s+name (\S+)", commands):
            dependencies.add(dep)
            if dep.startswith(("/usr/lib/", "/System/Library/Frameworks/")):
                continue
            if dep == "@executable_path/../Python" and binary == runtime / "bin/python3":
                continue
            raise ValueError((arch, binary, dep))
    print(arch, len(binaries), "Mach-O files")
    print(*sorted(dependencies), sep="\n")
    modules = sorted(path.name.split(".")[0] for path in extensions)
    output("arch", "-" + arch, runtime / "bin/python3", "-I", "-S", "-B", "-c",
           "import importlib, sys; [importlib.import_module(m) for m in sys.argv[1:]]", *modules)
    version = output("arch", "-" + arch, "/usr/bin/perl",
                     contents / "Resources/ExifTool/exiftool", "-config", "", "-ver")
    print(arch, len(modules), "extensions imported, ExifTool", version.strip())
