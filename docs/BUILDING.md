# Building Pi Manager

Use a native Python installation matching the target architecture. Follow the [source setup](../README.md#quick-start-from-source) through dependency installation. Run the following commands from the repository root with the virtual environment active.

On Linux, install the Qt platform libraries for X11 or Wayland, including libxcb-cursor for XCB. On macOS, synced folders may hide Qt plugins. If Qt cannot find an installed plugin, recreate the virtual environment outside the synced folder.

## Automated releases

[Release workflow](../.github/workflows/release.yml) runs the same native packaging scripts as local builds. GitHub Actions must be enabled and the workflow must be on the default branch for manual runs.

1. Select **Actions → Release → Run workflow** on the intended branch. Manual runs test and package all five targets and retain temporary workflow artifacts for three days. They never publish a release.
2. Check each package on its target platform. For 0.4.2, confirm the application version, workflow version and packaging filenames match. Update them together for future versions.
3. When ready to publish, push the tag `v0.4.2` on the reviewed commit. Every `v*` tag triggers a fresh build. A mismatched tag fails validation.

Only a successful tag matrix enables the publish job. It verifies all five checksums and uploads the packages and `PiManager-0.4.2-SHA256SUMS.txt` to [GitHub Releases](https://github.com/0x01-SIA/pi-dash/releases). Build jobs have read-only repository access. Only the release job receives `contents: write`. No personal token is required. Existing releases are never overwritten by the workflow.

Linux jobs verify the native [appimagetool](https://github.com/AppImage/appimagetool/releases/tag/continuous) and [runtime](https://github.com/AppImage/type2-runtime/releases/tag/continuous) against SHA-256 values in the workflow. Upstream continuous releases can change. Review new binaries and update both architectures’ hashes before retrying a checksum failure.

## Tests

```sh
python -m unittest discover -s Tests -v
```

Tests include Linux payloads, counter resets, PID reuse, service restarts, invalid inputs, profile migration, mocked credential rotation, an ephemeral loopback SSH server and an offscreen Qt dashboard with fixture data. The SSH test uses temporary host keys and a temporary known-hosts file. No Pi is needed. Before release, also check real SSH identities, native credential prompts, both desktop appearances, terminal interaction and privileged operations on a disposable device.

## Native distributions

Install build dependencies in the activated environment with `python -m pip install -r requirements-build.txt`. Run `python scripts/icons.py` to regenerate the checked-in ICNS, multi-size ICO and 512 px PNG from `pi-dash.png`. Each packaging script invokes PyInstaller via `scripts/freeze.py`.

| Host and architecture | Additional build tools | Command | Output in `dist/` |
| --- | --- | --- | --- |
| macOS ARM64 or Intel x86_64 | Apple Command Line Tools, codesign and hdiutil | `scripts/macos.sh` | `PiManager-0.4.2-<arch>.dmg` |
| Windows x86_64 | Inno Setup 6.3+ with ISCC.exe on PATH | `.\scripts\windows.ps1` | `PiManager-0.4.2-x86_64-Setup.exe` |
| Linux x86_64 or ARM64 | Bash, binutils, native appimagetool on PATH, FUSE if needed | `scripts/linux.sh` | `PiManager-0.4.2-<x86_64 or aarch64>.AppImage` |

On macOS, drag Pi Manager to Applications. The staged bundle is ad-hoc signed and verified before image creation. It is not notarized. Windows builds a per-user installer without a publisher signature. On Linux, build on the oldest compatible distribution you intend to support and mark the resulting AppImage executable. The host provides glibc and desktop integration. Packaging scripts do not cross-compile or publish releases.

## Cleanup

Run `python scripts/clean.py` from the repository root to remove build output, local build and test caches. Add `--dist` to also delete releases. Both forms preserve the virtual environment and device settings. Successful platform builds clean intermediate files.

The PyInstaller spec keeps the native Qt platform and input plugins and omits optional plotting backends, unused Qt modules and plugin groups. Pillow is only required for icon generation. Runtime dependencies are listed in `requirements.txt`.
