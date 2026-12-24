"""Remove generated project files. Keep environments and releases by default."""

import argparse
import shutil
from pathlib import Path

root = Path(__file__).resolve().parents[1]
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("--dist", action="store_true", help="also delete packaged releases")
args = parser.parse_args()
paths = ["build", ".build", ".ruff_cache", ".pytest_cache", "Pi Manager.spec"]
if args.dist:
    paths.append("dist")
for folder in ("", "Tests", "pimanager", "scripts"):
    paths.extend(str(Path(folder) / name) for name in ("__pycache__", ".DS_Store"))
for name in paths:
    path = root / name
    if path.is_symlink() or path.is_file():
        path.unlink()
    elif path.is_dir():
        shutil.rmtree(path)
