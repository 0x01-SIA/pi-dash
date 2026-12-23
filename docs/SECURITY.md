# SSH and security

## Authentication and host verification

Enable SSH on the Pi and choose **Add device**. Enter the host, port and username.

- **SSH key / agent** uses default identities, an SSH agent or an absolute private key path. Load encrypted keys into the agent first. AsyncSSH reads supported OpenSSH configuration in this mode.
- **Password** uses direct login and bypasses SSH configuration and agent authentication.

Choose **Test connection**. Verify an unfamiliar SHA256 fingerprint against a trusted source such as the Pi’s local console before accepting it. Acceptance writes the key to `~/.ssh/known_hosts` and retries the test. Changed or revoked keys are rejected. Investigate discrepancies before changing trusted keys.

Authentication, host key and credential errors pause polling for that device. After resolving the issue, save the profile or choose **Device → Reconnect**. The terminal uses the same profile and trust checks.

## Credentials

Testing a connection does not save the password. Saving a password profile uses macOS Keychain, Windows Credential Manager or Linux Secret Service. Linux requires a running Secret Service provider on the user’s D-Bus session. Storage failures are reported without a plaintext fallback.

Leave the password blank to reuse a saved credential for the same endpoint and username. Changing either requires a new password. Switching to key authentication or removing a device deletes its old credential.

Profiles use a JSON array with credential references. The default locations are listed below.

| Platform | Profile file |
| --- | --- |
| macOS | `~/Library/Application Support/Pi Manager/devices.json` |
| Windows | `%LOCALAPPDATA%\0x01\Pi Manager\devices.json` |
| Linux | `$XDG_CONFIG_HOME/Pi Manager/devices.json` (defaults to `~/.config/Pi Manager/devices.json`) |

A profile backup excludes passwords and private keys.

## Remote permissions

- Basic monitoring uses the SSH account’s normal permissions. Process arguments may expose secrets. Snapshots stay in memory.
- Service status and recent journal entries are limited to what the account can read.
- Service changes and power actions require existing noninteractive sudo access to the relevant `systemctl` commands. A power action may interrupt SSH before confirmation arrives. Check the device before retrying.
- Hostname, timezone and locale changes require noninteractive sudo access to `hostnamectl`, `timedatectl` and `localectl`, respectively. Changing the hostname leaves the saved SSH endpoint unchanged.

Grant only the commands needed for the intended actions. Pi Manager does not edit sudoers.
