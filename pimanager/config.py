import ipaddress
import json
import os
import re
import sys
import tempfile
from dataclasses import asdict, dataclass, replace
from pathlib import Path
from uuid import UUID, uuid4

from platformdirs import user_config_path

CONFIG = user_config_path("Pi Manager", "0x01") / "devices.json"
LEGACY = Path.home() / "Library/Application Support/lv.0x01.pimanager/devices.json"


def uid():
    return str(uuid4()).upper()


@dataclass(frozen=True)
class Device:
    id: str
    name: str
    host: str
    user: str
    port: int = 22
    interval: int = 5
    key: str = ""
    credential: str | None = None

    def __post_init__(self):
        UUID(self.id)
        if self.credential is not None:
            UUID(self.credential)
        if not re.fullmatch(r"[A-Za-z0-9_][A-Za-z0-9_.-]{0,252}", self.host):
            if "%" in self.host:
                raise ValueError("Invalid host")
            ipaddress.IPv6Address(self.host)
        if not self.name.strip() or not re.fullmatch(
            r"[a-zA-Z_][a-zA-Z0-9_.-]*", self.user
        ):
            raise ValueError("Check display name and username")
        if (
            type(self.port) != int
            or type(self.interval) != int
            or not 1 <= self.port <= 65535
            or not 1 <= self.interval <= 3600
        ):
            raise ValueError("Invalid port or interval")
        if not isinstance(self.key, str):
            raise ValueError("Invalid identity")
        if self.key:
            path = Path(self.key)
            if (
                self.credential
                or not path.is_absolute()
                or path.name.startswith("known_hosts")
                or path.name in ("config", "authorized_keys")
                or path.suffix == ".pub"
                or not self.key.isprintable()
            ):
                raise ValueError("Choose a private key or clear the identity")

    @property
    def endpoint(self):
        return f"{self.user}@{self.host}:{self.port}"

    def account(self):
        account = f"{self.endpoint}/{self.id}/{self.credential}"
        service = "lv.0x01.pimanager.ssh"
        if sys.platform == "win32":
            service += "/" + self.credential
        return service, account


def vault():
    if sys.platform == "darwin":
        from keyring.backends.macOS import Keyring
    elif sys.platform == "win32":
        from keyring.backends.Windows import WinVaultKeyring as Keyring
    else:
        from keyring.backends.SecretService import Keyring
    return Keyring()


def write(devices, path):
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(
        "w", dir=path.parent, delete=False, encoding="utf8"
    ) as f:
        json.dump([asdict(d) for d in devices], f, indent=2)
    try:
        os.replace(f.name, path)
    finally:
        Path(f.name).unlink(missing_ok=True)


def load(path=CONFIG, legacy=LEGACY if sys.platform == "darwin" else None):
    source = path if path.exists() else legacy
    if not source or not source.exists():
        return []
    data = json.loads(source.read_text(encoding="utf8"))
    if not isinstance(data, list):
        raise ValueError("Expected a device list")
    devices = []
    for item in data:
        if Path(item.get("key", "")).name.startswith("known_hosts"):
            item["key"] = ""
        devices.append(Device(**item))
    if len({UUID(d.id) for d in devices}) != len(devices):
        raise ValueError("Duplicate device ID")
    if source != path:
        write(devices, path)
    return devices


def save(devices, d, password="", remove=False, path=CONFIG):
    old = next((x for x in devices if x.id == d.id), None)
    if password:
        d = replace(d, credential=uid())
        vault().set_password(*d.account(), password)
    updated = [d if x == old else x for x in devices if not (remove and x == old)]
    if not old and not remove:
        updated.append(d)
    try:
        write(updated, path)
    except Exception:
        if password:
            vault().delete_password(*d.account())
        raise
    warning = ""
    if old and old.credential and (remove or old.credential != d.credential):
        try:
            vault().delete_password(*old.account())
        except Exception as e:
            warning = "Could not remove previous password: " + str(e)
    return updated, warning
