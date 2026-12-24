# Technical overview

## Architecture

Pi Manager runs on the desktop. The Qt main thread handles the dashboard, charts and terminal. A worker thread runs an asyncio event loop for AsyncSSH. Qt signals deliver results to the interface.

Each device runs an independent polling cycle. The worker sends a batch of shell commands, then waits for the configured interval (five seconds by default). The connection timeout is seven seconds and the command timeout is 18 seconds. The client parses the output and keeps history in memory. Selecting a device changes the view while polling continues for all devices.

## Dependencies

Install the Python packages on the desktop running Pi Manager. The Pi needs SSH access, a Linux shell, standard utilities and readable `/proc` and `/sys` files. Service management requires systemd. Basic monitoring needs no Pi Manager installation or sudo access on the Pi.

| Package | Version in [requirements.txt](../requirements.txt) | Used for |
| --- | --- | --- |
| PySide6-Essentials | `>=6.8.3,<6.9` | Qt desktop interface |
| pyqtgraph | `>=0.13.7,<1` | Live charts |
| asyncssh | `>=2.20,<3` | SSH monitoring and interactive shells |
| keyring | `>=25,<27` | Password storage |
| platformdirs | `>=4,<5` | Platform-specific profile locations |
| pyte | `>=0.8.2,<1` | Terminal emulation |

[requirements-build.txt](../requirements-build.txt) includes the runtime packages and adds PyInstaller (`>=6.12,<7`) for packaging and Pillow (`>=11,<14`) for icon generation.

## Release targets

The [release workflow](../.github/workflows/release.yml) uses native Python 3.12 and binary wheels. Each job checks the interpreter architecture, validates dependencies with `pip check` and runs the test suite with Qt’s offscreen plugin before packaging.

| GitHub runner | Architecture | Package suffix |
| --- | --- | --- |
| `macos-15` | ARM64 | `arm64.dmg` |
| `macos-15-intel` | x86_64 | `x86_64.dmg` |
| `windows-2025` | x86_64 | `x86_64-Setup.exe` |
| `ubuntu-24.04` | x86_64 | `x86_64.AppImage` |
| `ubuntu-24.04-arm` | ARM64 | `aarch64.AppImage` |

[PySide6 Essentials 6.8.3](https://pypi.org/project/PySide6-Essentials/6.8.3/#files) provides a universal macOS wheel, Windows x64 wheel and Linux wheels targeting glibc 2.28 on x86_64 and 2.39 on ARM64. Both Linux builds use Ubuntu 24.04. AppImages rely on host glibc and desktop libraries. Compatibility with older distributions is unverified.

See [Building Pi Manager](BUILDING.md#automated-releases) for publication controls and checksum verification.

## Dashboard metrics

History windows span 1, 5, 15 or 60 minutes. CPU and network rates require two samples. An ellipsis indicates a pending measurement. Unavailable readings show N/A.

| Metric | Calculation or source |
| --- | --- |
| CPU | Percentage of elapsed CPU ticks across all cores excluding idle and I/O wait. |
| RAM | 100 × (MemTotal − MemAvailable) / MemTotal from `/proc/meminfo`. |
| Temperature | First CPU or SoC thermal zone reading divided by 1,000 to convert millidegrees to °C. |
| Disk | Space used on the root filesystem. |
| CPU frequency | Current frequency reported for CPU 0. |
| Throttling | Current and historical flags from `vcgencmd get_throttled`. |
| Network RX and TX | Change in received or transmitted bytes divided by elapsed seconds, displayed in decimal units. |

The network view lists physical and virtual interfaces. Totals include only non-loopback interfaces with a sysfs device link to avoid double counting tunnel or bridge traffic. Link speed and Wi-Fi signal depend on driver support.

## Services

The Services tab requests loaded systemd units every five seconds while visible. CPU usage is the change in cgroup CPU time divided by elapsed device uptime and online CPU count, expressed as a percentage. A restart resets the baseline.

RAM is reported in decimal MB for the whole service cgroup. The client uses systemd’s `CPUUsageNSec` and `MemoryCurrent`, then readable cgroup v2 counters or the cgroup v1 memory counter where available. An ≈ prefix marks RAM estimated from visible processes. Shared pages can be counted more than once.

## Processes

The Processes tab requests a separate snapshot every five seconds while visible. Each request finishes before the next starts. CPU usage is the change in process user and system ticks divided by the change in aggregate CPU ticks. One busy core on a four-core system accounts for about 25%. A new start time resets the baseline for a reused PID.

RAM is resident memory in decimal MB and as a percentage of total RAM. Shared pages may appear in multiple processes. The kernel thread filter checks `PF_KTHREAD`.
