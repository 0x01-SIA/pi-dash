#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")/.."
arch=$(python -c 'import platform;print(platform.machine())')
python scripts/freeze.py
mkdir -p dist
stage=$(mktemp -d -t pimanager)
trap 'rm -rf "$stage"' EXIT
app="$stage/Pi Manager.app"
ditto --noextattr 'build/frozen/Pi Manager.app' "$app"
for key in CFBundleVersion CFBundleShortVersionString; do
  plutil -replace "$key" -string 0.4.2 "$app/Contents/Info.plist"
done
chflags -R nohidden "$app"
xattr -cr "$app"
codesign --deep --force --sign - "$app"
codesign --verify --deep --strict "$app"
ln -s /Applications "$stage/Applications"
image="dist/PiManager-0.4.2-$arch.dmg"
hdiutil create -ov -volname 'Pi Manager' -srcfolder "$stage" -format UDZO "$image"
hdiutil verify "$image"
python scripts/clean.py
