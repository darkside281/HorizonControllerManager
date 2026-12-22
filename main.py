"""Entry point for Horizon Controller Manager."""

import signal
import sys
from pathlib import Path

from PyQt6.QtWidgets import QApplication

from dualsense_studio.main_window import MainWindow


def main() -> int:
    signal.signal(signal.SIGINT, signal.SIG_DFL)

    app = QApplication(sys.argv)
    app.setApplicationName("Horizon Controller Manager")

    desktop_paths = [
        Path.home() / ".local" / "share" / "applications" / "dualsense-studio.desktop",
        Path("/usr/share/applications/dualsense-studio.desktop"),
    ]
    if any(p.exists() for p in desktop_paths):
        app.setDesktopFileName("dualsense-studio")

    start_minimized = "--minimized" in sys.argv[1:]
    window = MainWindow()
    if not (start_minimized and window.tray_available()):
        window.show()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
