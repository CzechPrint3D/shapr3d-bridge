#!/bin/zsh
# Builds the universal helper app into the Python package. Needs the Xcode command line tools.
# NOTE: the app is ad-hoc signed, so every new build needs the two macOS permissions again. Rebuild only when main.swift changed.
set -euo pipefail
cd "${0:A:h}"
APP="../src/shapr3d_bridge/helper/Bridge Helper for Shapr3D.app"
VERSION=$(sed -n 's/^version = "\(.*\)"/\1/p' ../pyproject.toml | head -1)
TMP=$(mktemp -d); trap 'rm -rf "$TMP"' EXIT
for arch in arm64 x86_64; do swiftc -O -swift-version 5 -target $arch-apple-macos14.0 main.swift -o "$TMP/$arch"; done
rm -rf "$APP"; mkdir -p "$APP/Contents/MacOS"
lipo -create "$TMP/arm64" "$TMP/x86_64" -output "$APP/Contents/MacOS/helper"
cat > "$APP/Contents/Info.plist" <<P
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0"><dict>
<key>CFBundleIdentifier</key><string>io.github.shapr3d-bridge.helper</string>
<key>CFBundleName</key><string>Bridge Helper for Shapr3D</string>
<key>CFBundleExecutable</key><string>helper</string>
<key>CFBundlePackageType</key><string>APPL</string>
<key>CFBundleShortVersionString</key><string>$VERSION</string>
<key>CFBundleVersion</key><string>1</string>
<key>LSMinimumSystemVersion</key><string>14.0</string>
<key>LSUIElement</key><true/>
</dict></plist>
P
# Hardened runtime: without it any program could load its own code into the helper (DYLD_INSERT_LIBRARIES) and use its permissions.
codesign --force --options runtime --sign - "$APP" 2>/dev/null
codesign --verify --strict "$APP"
[[ "$(codesign -dv "$APP" 2>&1)" == *"flags=0x10002(adhoc,runtime)"* ]] || { echo "the helper is not protected by the hardened runtime" >&2; exit 1; }
lipo -archs "$APP/Contents/MacOS/helper"
shasum -a 256 "$APP/Contents/MacOS/helper" | cut -d' ' -f1
