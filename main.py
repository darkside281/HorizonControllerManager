"""Entry point for Horizon Controller Manager."""

import signal
import sys
import time
from pathlib import Path

from PyQt6.QtNetwork import QLocalServer, QLocalSocket
from PyQt6.QtWidgets import QApplication

from dualsense_studio.main_window import MainWindow

IPC_SERVER_NAME = "horizon-controller-manager-ipc"


def _close_previous_instance() -> None:
    """If another instance is running, ask it to quit and wait briefly for its socket to clear."""
    sock = QLocalSocket()
    sock.connectToServer(IPC_SERVER_NAME)
    if sock.waitForConnected(250):
        sock.write(b"QUIT\n")
        sock.waitForBytesWritten(300)
        sock.disconnectFromServer()
        time.sleep(0.35)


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

    _close_previous_instance()

    QLocalServer.removeServer(IPC_SERVER_NAME)
    ipc_server = QLocalServer(app)
    ipc_server.listen(IPC_SERVER_NAME)

    start_minimized = "--minimized" in sys.argv[1:]
    window = MainWindow()

    def _on_ipc_connection() -> None:
        conn = ipc_server.nextPendingConnection()
        if conn is None:
            return
        conn.waitForReadyRead(200)
        data = bytes(conn.readAll())
        conn.close()
        if b"QUIT" in data:
            ipc_server.close()
            window._quit_app()

    ipc_server.newConnection.connect(_on_ipc_connection)

    if not (start_minimized and window.tray_available()):
        window.show()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
