"""Entry point for Horizon Controller Manager."""

import os
import signal
import sys
import time
from pathlib import Path

from PyQt6.QtNetwork import QLocalServer, QLocalSocket
from PyQt6.QtWidgets import QApplication

from dualsense_studio.main_window import MainWindow

IPC_SERVER_NAME = "horizon-controller-manager-ipc"
PID_FILE = Path.home() / ".config" / "dualsense-studio" / "app.pid"


def _close_previous_instance() -> None:
    """Close any previously running instance via IPC socket and PID lockfile."""
    my_pid = os.getpid()

    sock = QLocalSocket()
    sock.connectToServer(IPC_SERVER_NAME)
    if sock.waitForConnected(250):
        sock.write(b"QUIT\n")
        sock.waitForBytesWritten(300)
        sock.disconnectFromServer()
        time.sleep(0.35)

    if PID_FILE.exists():
        try:
            old_pid = int(PID_FILE.read_text().strip())
            if old_pid != my_pid and old_pid > 1:
                os.kill(old_pid, signal.SIGTERM)
                for _ in range(10):
                    time.sleep(0.05)
                    try:
                        os.kill(old_pid, 0)
                    except OSError:
                        break
        except Exception:
            pass

    try:
        PID_FILE.parent.mkdir(parents=True, exist_ok=True)
        PID_FILE.write_text(str(my_pid))
    except Exception:
        pass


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
