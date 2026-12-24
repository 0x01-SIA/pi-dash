#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
export LC_ALL=C
case $(uname -m) in
  x86_64) export ARCH=x86_64; machine='Advanced Micro Devices X86-64' ;;
  aarch64) export ARCH=aarch64; machine=AArch64 ;;
  *) echo 'Build on x86_64 or aarch64 Linux' >&2; exit 1 ;;
esac

check_binary() {
  test -x "$1" || { echo "Missing or non-executable: $1" >&2; exit 1; }
  local header
  header=$(readelf -h "$1")
  [[ $header =~ Machine:[[:space:]]+$machine$'\n' ]] || {
    echo "Expected a native $ARCH executable: $1" >&2
    exit 1
  }
}

python scripts/freeze.py
mkdir -p dist
work=$(mktemp -d "$PWD/build/PiManager.XXXXXX")
trap 'rm -rf "$work"' EXIT
# Keep the temporary parent private. The packaged root must be traversable by all users.
app="$work/PiManager.AppDir"
install -d -m 0755 "$app" "$app/usr/bin" "$app/usr/share/applications"
mv 'build/frozen/Pi Manager' "$app/usr/bin/pi-manager"
binary='usr/bin/pi-manager/Pi Manager'
chmod 0755 "$app/$binary"
check_binary "$app/$binary"
install -m 0644 pi-manager.png "$app/"
ln -s pi-manager.png "$app/.DirIcon"
cat > "$app/AppRun" <<'RUN'
#!/bin/sh
exec "$(dirname "$0")/usr/bin/pi-manager/Pi Manager" "$@"
RUN
chmod 0755 "$app/AppRun"
cat > "$app/pi-manager.desktop" <<'DESKTOP'
[Desktop Entry]
Type=Application
Name=Pi Manager
Exec=AppRun
Icon=pi-manager
Categories=System;Monitor;
Terminal=false
DESKTOP
install -m 0644 "$app/pi-manager.desktop" "$app/usr/share/applications/"
meta=usr/share/metainfo/pi-manager.appdata.xml
canonical="$app/usr/share/metainfo/lv._0x01.PiManager.metainfo.xml"
install -Dm0644 "scripts/linux/$meta" "$canonical"
chmod -R a+rX "$app"
desktop-file-validate "$app/pi-manager.desktop"
# AppStream checks the reverse-DNS filename. AppImage expects the desktop basename.
appstreamcli validate-tree --no-net "$app"
mv "$canonical" "$app/$meta"
appstreamcli validate --no-net "$app/$meta"

image="$PWD/dist/PiManager-0.4.2-$ARCH.AppImage"
# Replace the tool's duplicate validate-tree pass with the two mandatory checks above.
APPIMAGE_EXTRACT_AND_RUN=1 appimagetool --no-appstream "$app" "$work/package.AppImage"
check_binary "$work/package.AppImage"
(
  cd "$work"
  ./package.AppImage --appimage-extract > extract.log
  cd squashfs-root
  test -x AppRun
  check_binary "$binary"
  test -r .DirIcon
  for file in AppRun "$binary" pi-manager.desktop pi-manager.png "$meta"; do
    cmp "$app/$file" "$file"
  done
)
mv "$work/package.AppImage" "$image"
python scripts/clean.py
