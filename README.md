<img src="pi-manager.png" width="80" alt="Pi Manager logo">

# Pi Manager 0.4.2

Pi Manager is a desktop application for monitoring and managing Raspberry Pi devices over SSH. No agent is required on the Pi.

![Pi Manager dashboard showing device metrics](docs/light.png)

## Features

- Monitor CPU, memory, temperature, disk usage and network traffic across multiple devices.
- Inspect processes, manage systemd services and read recent logs.
- Change the hostname, timezone and locale, or restart and shut down a device.
- Open an interactive SSH terminal using a saved device profile.

## Supported systems

- **Desktop** — macOS (Apple Silicon or Intel), Windows (x86_64) and Linux (x86_64 or ARM64).
- **Device** — Raspberry Pi 3B, 3B+, 4 and 5 running Raspberry Pi OS, DietPi or another Debian-based Linux distribution with SSH enabled.

## Download and install

Open **Releases** on the GitHub repository and download the package for your operating system and architecture. If no package is available, run from source.

| Platform | Installation |
| --- | --- |
| macOS | Open the DMG and drag Pi Manager to Applications. The app is ad-hoc signed and unnotarized. |
| Windows | Run the unsigned per-user setup executable. |
| Linux | Enable execution in the AppImage file properties, then launch it. |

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
