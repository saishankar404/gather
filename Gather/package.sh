#!/bin/zsh
# Build the universal release separately from the development app.
set -eu
set -o pipefail
cd "${0:A:h}/.."
version=1.0.1
cache=${GATHER_CACHE:-"$HOME/Library/Caches/Gather-build"}
temp=$(mktemp -d)
trap 'rm -rf "$temp"' EXIT
app="$temp/image/Gather.app"
contents="$app/Contents"
res="$contents/Resources"
runtime="$res/runtime"
stdlib="$runtime/lib/python3.14"
mkdir -p "$cache" "$contents/MacOS" "$res/Gather" "$runtime/bin" "$stdlib/lib-dynload" dist
fetch() {
    local file="$cache/$1"
    if [[ ! -f "$file" ]]; then
        curl -fLsS --retry 3 "$2" -o "$file.part"
        mv "$file.part" "$file"
    fi
    print -r -- "$3  $file" | shasum -a 256 -c -
}
fetch python.pkg https://www.python.org/ftp/python/3.14.11/python-3.14.11-macos11.pkg ce89b7aaf6567e80fb08ff2e99626c5779ebf40cba81bcae477060a4b7eefbf9
fetch exiftool.tar.gz https://codeload.github.com/exiftool/exiftool/tar.gz/refs/tags/13.68 d258d058c14feaefbffcc6a1776c45cadd1d29ee3fa6ff5533f558ca8c8a9523
fetch Artistic https://raw.githubusercontent.com/Perl/perl5/v5.34.1/Artistic dd90d4f42e4dcadf5a7c09eea0189d93c7b37ae560c91f0f6d5233ed3b9292a2

pkgutil --check-signature "$cache/python.pkg" | grep 'Developer ID Installer: Python Software Foundation (BMM5U3QVKW)'
pkgutil --expand-full "$cache/python.pkg" "$temp/py"
py="$temp/py/Python_Framework.pkg/Payload/Versions/3.14"
cp "$py/Python" "$runtime/Python"
cp "$py/Resources/Python.app/Contents/MacOS/Python" "$runtime/bin/python3"
install_name_tool -id @loader_path/Python "$runtime/Python"
install_name_tool -change /Library/Frameworks/Python.framework/Versions/3.14/Python @executable_path/../Python "$runtime/bin/python3"
rsync -a --exclude=__pycache__ --exclude=test --exclude=tests --exclude=idlelib --exclude=tkinter \
    --exclude=turtledemo --exclude=site-packages --exclude=ensurepip --exclude=lib-dynload \
    --exclude='config-*' --exclude='_sysconfig*' --exclude='*.pyc' "$py/lib/python3.14/" "$stdlib/"
# Only ship extensions that rely on system libraries. SHA-2 uses CPython's built-in implementation.
for module in _bisect _blake2 _bz2 _codecs_cn _codecs_hk _codecs_iso2022 _codecs_jp _codecs_kr _codecs_tw \
    _csv _decimal _heapq _json _lzma _md5 _multibytecodec _pickle _posixsubprocess _queue _random \
    _sha1 _sha2 _sha3 _sqlite3 _struct array binascii fcntl grp math select termios unicodedata zlib; do
    cp "$py/lib/python3.14/lib-dynload/$module".*.so "$stdlib/lib-dynload/"
done
for binary in "$runtime/Python" "$runtime/bin/python3" "$stdlib"/lib-dynload/*.so; do
    lipo "$binary" -verify_arch arm64 x86_64
    codesign --force -s - "$binary"
done
"$runtime/bin/python3" -I -S -B -c 'import sqlite3, hashlib, zipfile, sys; print(sys.version, sys.prefix)'
tar -xzf "$cache/exiftool.tar.gz" -C "$temp" exiftool-13.68/{lib,exiftool,LICENSE,README}
mv "$temp/exiftool-13.68" "$res/ExifTool"
cp "$cache/Artistic" "$res/ExifTool/"
cp LICENSE "$res/"
cp assets/AppIcon.icns "$res/AppIcon.icns"
cp engine/merge.py engine/resume.py engine/transfer.py engine/progress.py engine/local_inputs.py "$res/"
cp Gather/gui_bridge.py "$res/Gather/"
cat > "$res/Notices.txt" <<'NOTICE'
Gather is distributed under the MIT license in LICENSE.
CPython 3.14.11 from python.org is bundled with a relocated library and
a reduced standard library. See runtime/lib/python3.14/LICENSE.txt.
ExifTool 13.68 by Phil Harvey is bundled as source under the Perl Artistic
License. See ExifTool/README and ExifTool/Artistic. It uses macOS Perl.
NOTICE
cat > "$contents/Info.plist" <<PLIST
<plist version="1.0"><dict>
<key>CFBundleExecutable</key><string>Gather</string>
<key>CFBundleIdentifier</key><string>local.gather.standalone</string>
<key>CFBundleName</key><string>Gather</string>
<key>CFBundleVersion</key><string>2</string>
<key>CFBundleShortVersionString</key><string>$version</string>
<key>LSMinimumSystemVersion</key><string>26.0</string>
  <key>CFBundleIconFile</key><string>AppIcon</string>
  <key>CFBundlePackageType</key><string>APPL</string>
<key>NSHighResolutionCapable</key><true/>
</dict></plist>
PLIST
for arch in arm64 x86_64; do
    swiftc -swift-version 6 -parse-as-library -O -D STANDALONE -target "$arch-apple-macosx26.0" Gather/*.swift -o "$temp/$arch"
done
lipo -create "$temp/arm64" "$temp/x86_64" -output "$contents/MacOS/Gather"
xattr -cr "$app"
codesign --force -s - "$app"
codesign --verify --deep --strict "$app"
ln -s /Applications "$temp/image/Applications"
name="Gather-$version-universal.dmg"
rw_dmg="$temp/rw-$name"
hdiutil create -quiet -format UDRW -fs HFS+ -volname "Gather $version" -srcfolder "$temp/image" "$rw_dmg"
attach_plist=$(hdiutil attach -plist -readwrite -noverify -noautoopen "$rw_dmg")
eval "$(printf '%s' "$attach_plist" | python3 -c '
import plistlib, shlex, sys
data = plistlib.loads(sys.stdin.buffer.read())
dev = mnt = ""
for item in data.get("system-entities", []):
    if item.get("mount-point"):
        dev = item.get("dev-entry", "")
        mnt = item.get("mount-point", "")
        break
print(f"dev={shlex.quote(dev)} mnt={shlex.quote(mnt)}")
')"
test -n "$mnt" && test -d "$mnt"
cp assets/AppIcon.icns "$mnt/.VolumeIcon.icns"
if command -v SetFile >/dev/null 2>&1; then
    SetFile -a C "$mnt"
fi
hdiutil detach -quiet "$dev"
hdiutil convert -quiet "$rw_dmg" -format UDZO -imagekey zlib-level=9 -o "$temp/$name"
hdiutil verify -quiet "$temp/$name"
mv "$temp/$name" "dist/$name"
(cd dist && shasum -a 256 "$name" > "$name.sha256")
