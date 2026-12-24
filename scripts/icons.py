from pathlib import Path

from PIL import Image

root = Path(__file__).resolve().parents[1]
im = Image.open(root / "pi-dash.png").convert("RGBA")
for ext in ("icns", "ico", "png"):
    size = 1024 if ext == "icns" else 512
    im.resize((size, size), Image.Resampling.LANCZOS).save(root / f"pi-manager.{ext}")
