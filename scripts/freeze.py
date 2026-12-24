"""Generate a platform-specific PyInstaller spec from repository paths."""

import os
from pathlib import Path

from PyInstaller.__main__ import run

os.chdir(Path(__file__).resolve().parents[1])
os.environ["PYINSTALLER_CONFIG_DIR"] = str(Path("build/cache").resolve())
run(
    [
        "--noconfirm",
        "--distpath",
        "build/frozen",
        "--workpath",
        "build/work",
        "scripts/manager.spec",
    ]
)
