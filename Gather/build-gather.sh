#!/bin/zsh
set -eu
cd "${0:A:h}/.."
app=Gather.app/Contents
mkdir -p "$app/MacOS" "$app/Resources"
cp assets/AppIcon.icns "$app/Resources/AppIcon.icns"
swiftc -swift-version 6 -parse-as-library -O -target "$(uname -m)-apple-macosx13.0" Gather/*.swift -o "$app/MacOS/Gather"
cat > "$app/Info.plist" <<'PLIST'
<plist version="1.0"><dict>
<key>CFBundleExecutable</key><string>Gather</string>
<key>CFBundleIdentifier</key><string>local.gather.mac</string>
<key>CFBundleName</key><string>Gather</string>
<key>CFBundleIconFile</key><string>AppIcon</string>
<key>CFBundlePackageType</key><string>APPL</string>
<key>LSMinimumSystemVersion</key><string>13.0</string>
<key>NSHighResolutionCapable</key><true/>
</dict></plist>
PLIST
codesign --force -s - Gather.app
