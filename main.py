import sys
from pathlib import Path

from PySide6.QtGui import QIcon
from PySide6.QtWidgets import QApplication, QMessageBox

from pimanager import config
from pimanager.dashboard import Window
from pimanager.theme import install


def main():
    app = QApplication(sys.argv)
    app.setApplicationName("Pi Manager")
    app.setApplicationVersion("0.4.2")
    install(app)
    logo = QIcon(str(Path(__file__).with_name("pi-manager.png")))
    app.setWindowIcon(logo)
    try:
        devices = config.load()
    except Exception as e:
        QMessageBox.critical(None, "Check devices.json", str(e))
        return 1
    window = Window(devices, logo)
    window.show()
    app.aboutToQuit.connect(window.worker.close)
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
