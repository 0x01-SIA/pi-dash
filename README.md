
<img src="pi-manager.png" width="80" alt="Pi Manager logo">

# Pi Manager 0.4.2

Pi Manager is a lightweight desktop application for monitoring and managing Raspberry Pi devices over SSH. No additional software or agent is required on the managed device.

Despite its name, Pi Manager also works with other compatible Linux machines — servers, routers, toasters and whatnot.

![Pi Manager dashboard showing device metrics](docs/pi-manager.png)

## Features

- Monitor CPU usage, memory, temperature, disk usage and network traffic across multiple devices.
- Inspect running processes, manage systemd services and view recent system logs.
- Configure hostname, timezone and locale settings.
- Restart or shut down devices remotely.
- Open an interactive SSH terminal using a saved device profile.

## Supported systems

**Desktop platforms**

- macOS — Apple Silicon and Intel
- Windows — x86_64
- Linux — x86_64 and ARM64

**Managed devices**

- Raspberry Pi 3B, 3B+, 4 and 5
- Raspberry Pi OS, DietPi and other Debian-based Linux distributions

Other Linux devices may also work, depending on the available system utilities. An active SSH service is required.

## Download and installation

Download the appropriate package from [GitHub Releases](https://github.com/0x01-SIA/pi-dash/releases).

If no package is available for your platform, you can [run the application from source](#quick-start-from-source).

| Platform | Installation |
| --- | --- |
| macOS | Download `arm64.dmg` for Apple Silicon or `x86_64.dmg` for Intel. Open the disk image and drag Pi Manager into Applications. The application is ad-hoc signed and not notarized. |
| Windows | Run the unsigned `x86_64-Setup.exe` installer. Installation is performed for the current user. |
| Linux | Download `x86_64.AppImage` or `aarch64.AppImage`, make it executable and launch it. Requires a graphical desktop environment and glibc 2.39 or newer. |

### Package verification

Before running the downloaded package, verify its SHA-256 checksum against the corresponding entry in `PiManager-0.4.2-SHA256SUMS.txt`.

| Platform | Command |
| --- | --- |
| macOS | `shasum -a 256 <filename>` |
| Windows PowerShell | `Get-FileHash <filename> -Algorithm SHA256` |
| Linux | `sha256sum <filename>` |

### Connecting a device

1. Launch Pi Manager and select **Add device**.
2. Enter the SSH connection details.
3. Select **Test connection**.
4. Verify the SSH host fingerprint before accepting it.
5. Save the device profile.

## Quick start from source

Clone the repository or download and extract it using **Code → Download ZIP** on GitHub.

Python 3.11 or newer and compatible Qt wheels are required. Python 3.12 has been tested on Apple Silicon.

### macOS and Linux

```sh
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python main.py
```

### Windows PowerShell

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python main.py
```

## Documentation

- [Building, testing and packaging](docs/BUILDING.md)
- [Architecture, dependencies and metric calculations](docs/TECHNICAL.md)
- [SSH authentication, credential storage and permissions](docs/SECURITY.md)

## Licence

Released under the [MIT Licence](LICENSE).

© 2026 0x01, SIA
