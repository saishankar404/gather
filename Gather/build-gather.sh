#!/bin/zsh
set -eu
cd "${0:A:h}/.."
app=Gather.app/Contents
mkdir -p "$app/MacOS"
swiftc -swift-version 6 -parse-as-library -O Gather/*.swift -o "$app/MacOS/Gather"
cat > "$app/Info.plist" <<'PLIST'
<plist version="1.0"><dict>
<key>CFBundleExecutable</key><string>Gather</string>
<key>CFBundleIdentifier</key><string>local.gather.mac</string>
<key>CFBundleName</key><string>Gather</string>
<key>CFBundlePackageType</key><string>APPL</string>
<key>NSHighResolutionCapable</key><true/>
</dict></plist>
PLIST
codesign --force -s - Gather.app
