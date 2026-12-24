from PyInstaller.utils.hooks import collect_submodules, collect_data_files
import sys
from pathlib import Path

root = Path(SPECPATH).parent
icon = root / ("pi-manager." + {"darwin": "icns", "win32": "ico", "linux": "png"}[sys.platform])
excluded = ["matplotlib", "scipy", "IPython", "tkinter", "PIL", "pyqtgraph.examples"]
excluded += ["PySide6.Qt" + module for module in
             ("Qml", "Quick", "Test", "Svg", "PrintSupport", "Sql", "Multimedia")]
a = Analysis([str(root / "main.py")], excludes=excluded, hiddenimports=collect_submodules("asyncssh") + ["PySide6.QtOpenGL", "PySide6.QtOpenGLWidgets"],
             datas=collect_data_files("pyqtgraph", excludes=["examples/**"]) + [(str(root / name), ".") for name in ("pi-manager.png", "LICENSE")])

def needed(entry):
    path = entry[0].replace("\\", "/")
    if "/Qt/plugins/" not in path:
        return True
    plugin = path.split("/Qt/plugins/", 1)[1]
    return not plugin.startswith(("networkinformation/", "tls/", "iconengines/", "imageformats/")) and " 2." not in plugin

a.binaries = [entry for entry in a.binaries if needed(entry)]
pyz = PYZ(a.pure)
exe = EXE(pyz, a.scripts, [], exclude_binaries=True, name="Pi Manager",
          console=False, icon=str(icon))
coll = COLLECT(exe, a.binaries, a.datas, name="Pi Manager")
if sys.platform == "darwin":
    app = BUNDLE(coll, name="Pi Manager.app", icon=str(icon),
                 bundle_identifier="lv.0x01.pimanager")
