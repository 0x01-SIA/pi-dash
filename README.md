<img src="pi-manager.png" width="80" alt="Pi Manager logo">

# Pi Manager 0.4.2

Pi Manager is a desktop application for monitoring and managing Raspberry Pi devices over SSH. No agent is required on the Pi.

![Pi Manager dashboard showing device metrics](docs/pi-manager.png)

## Features

- Monitor CPU, memory, temperature, disk usage and network traffic across multiple devices.
- Inspect processes, manage systemd services and read recent logs.
- Change the hostname, timezone and locale, or restart and shut down a device.
- Open an interactive SSH terminal using a saved device profile.

## Supported systems

- **Desktop** — macOS (Apple Silicon or Intel), Windows (x86_64) and Linux (x86_64 or ARM64).
- **Device** — Raspberry Pi 3B, 3B+, 4 and 5 running Raspberry Pi OS, DietPi or another Debian-based Linux distribution with SSH enabled.

## Download and install

Download the matching package from [GitHub Releases](https://github.com/0x01-SIA/pi-dash/releases). If your platform has no published package, [run from source](#quick-start-from-source).

| Platform | Package and installation |
| --- | --- |
| macOS | Choose `arm64.dmg` for Apple Silicon or `x86_64.dmg` for Intel. Open the image and drag Pi Manager to Applications. The app is ad-hoc signed and unnotarized. |
| Windows x86_64 | Run the unsigned `x86_64-Setup.exe` installer for your user account. |
| Linux | Choose `x86_64.AppImage` or `aarch64.AppImage`. Enable execution in file properties and launch it. Use a graphical desktop with glibc 2.39 or newer. |

Before opening the package, compare its SHA-256 digest with the matching entry in `PiManager-0.4.2-SHA256SUMS.txt`. Use `shasum -a 256` on macOS, `Get-FileHash` in PowerShell or `sha256sum` on Linux followed by the filename.

Choose **Add device**, enter the SSH connection details and select **Test connection**. Verify the host fingerprint before accepting it, then save the profile.

## Quick start from source

Download and extract **Code → Download ZIP** from GitHub or clone the repository. Open a terminal in the project directory. Use Python 3.11 or newer with compatible Qt wheels. Python 3.12 is tested on Apple Silicon.

**macOS and Linux**

```sh
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python main.py
```

**Windows PowerShell**

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python main.py
```

## Documentation

- [Build, test and package the application](docs/BUILDING.md)
- [Architecture, dependencies and metric calculations](docs/TECHNICAL.md)
- [SSH authentication, credentials and permissions](docs/SECURITY.md)

## Licence

[MIT Licence](LICENSE) © 2026 0x01, SIA
