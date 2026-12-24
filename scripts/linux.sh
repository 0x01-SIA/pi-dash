#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
case $(uname -m) in
  x86_64|aarch64) export ARCH=$(uname -m);;
  *) echo 'Build on x86_64 or aarch64 Linux' >&2; exit 1;;
esac
python scripts/freeze.py
mkdir -p dist
app=$(mktemp -d "$PWD/build/PiManager.XXXXXX")
trap 'rm -rf "$app"' EXIT
mv 'build/frozen/Pi Manager' "$app/app"
cp pi-manager.png "$app/"
cat > "$app/AppRun" <<'RUN'
#!/bin/sh
exec "$(dirname "$0")/app/Pi Manager" "$@"
RUN
chmod +x "$app/AppRun"
cat > "$app/pi-manager.desktop" <<'DESKTOP'
[Desktop Entry]
Type=Application
Name=Pi Manager
Exec=AppRun
Icon=pi-manager
Categories=System;Monitor;
DESKTOP
appimagetool "$app" "dist/PiManager-0.4.2-$ARCH.AppImage"
python scripts/clean.py
