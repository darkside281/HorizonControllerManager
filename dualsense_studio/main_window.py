"""Main window for Horizon Controller Manager."""

from __future__ import annotations

from copy import deepcopy
import json
import math
import os
import sys
import time
from pathlib import Path
from typing import Dict, List, Optional, Tuple

from PyQt6.QtCore import QPointF, QRectF, QThread, Qt, QTimer, pyqtSignal
from PyQt6.QtGui import QAction, QColor, QIcon, QPainter, QPainterPath, QPen, QPixmap
from PyQt6.QtWidgets import (
    QApplication,
    QCheckBox,
    QColorDialog,
    QComboBox,
    QFileDialog,
    QFormLayout,
    QFrame,
    QGridLayout,
    QGroupBox,
    QHBoxLayout,
    QInputDialog,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMainWindow,
    QMenu,
    QMessageBox,
    QPlainTextEdit,
    QProgressBar,
    QPushButton,
    QRadioButton,
    QSizePolicy,
    QSlider,
    QSpinBox,
    QStackedWidget,
    QSystemTrayIcon,
    QVBoxLayout,
    QWidget,
)

from . import __version__
from .backend import (
    BluetoothReorderWorker,
    ControllerDevice,
    EvdevReaderWorker,
    InputState,
    MotionState,
    UpdateCheckWorker,
    check_led_permissions,
    check_system_dependencies,
    install_udev_rules_gui,
    list_controllers,
    power_off_controller,
    read_battery,
    read_info,
    read_xbox_info,
    set_attenuation,
    set_lightbar,
    set_lightbar_state,
    set_mic_led,
    set_microphone_state,
    set_microphone_volume,
    set_player_leds,
    set_speaker_state,
    set_trigger_effect,
    set_volume,
    trigger_rumble,
)
from .controller_widget import DualSenseWidget
from .dsu_server import DsuServer
from .remapper import GAMEPAD_TARGETS, KEY_MOUSE_TARGETS, SOURCE_BUTTONS, VirtualRemapper

CONFIG_PATH = Path.home() / ".config" / "dualsense-studio" / "settings.json"
AUTOSTART_PATH = Path.home() / ".config" / "autostart" / "dualsense-studio.desktop"
_BASE_DIR = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent.parent))
RUN_SCRIPT_PATH = Path(os.environ["APPIMAGE"]) if os.environ.get("APPIMAGE") else (_BASE_DIR / "run.sh")
ASSETS_DIR = _BASE_DIR / "assets"
LOGO_PATH = ASSETS_DIR / "logo.svg"
TRAY_WHITE_PATH = ASSETS_DIR / "tray-white.svg"
TRAY_BLACK_PATH = ASSETS_DIR / "tray-black.svg"

DARK_STYLESHEET = """
QMainWindow, QWidget {
    background-color: #0f172a;
    color: #e2e8f0;
    font-family: "Inter", "Noto Sans", "Sans";
    font-size: 13px;
}
QLabel, QCheckBox, QSlider {
    background-color: transparent;
}
QStackedWidget, QStackedWidget > QWidget {
    background-color: transparent;
}
QGroupBox {
    background-color: #131d33;
    border: 1px solid #24324d;
    border-radius: 10px;
    margin-top: 10px;
    padding-top: 12px;
    font-weight: bold;
    color: #94a3b8;
}
QGroupBox::title {
    subcontrol-origin: margin;
    left: 12px;
    padding: 0 6px;
    background-color: #131d33;
    color: #5eead4;
}
QPushButton {
    background-color: #1e293b;
    border: 1px solid #334155;
    border-radius: 6px;
    padding: 7px 12px;
    color: #e2e8f0;
    font-weight: 600;
}
QPushButton#presetBtn {
    padding: 6px 6px;
    font-size: 12px;
}
QPushButton:hover {
    background-color: #26354d;
    border-color: #38bdf8;
}
QPushButton:pressed {
    background-color: #0f172a;
}
QPushButton#primaryBtn {
    background-color: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #0284c7, stop:1 #0d9488);
    border-color: #38bdf8;
    color: white;
}
QPushButton#primaryBtn:hover {
    background-color: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #0ea5e9, stop:1 #14b8a6);
}
QPushButton#dangerBtn {
    background-color: #881337;
    border-color: #be123c;
    color: white;
}
QPushButton#dangerBtn:hover {
    background-color: #9f1239;
}
QComboBox {
    background-color: #1e293b;
    border: 1px solid #334155;
    border-radius: 6px;
    padding: 4px 10px;
    color: #e2e8f0;
}
QSpinBox {
    background-color: #1e293b;
    border: 1px solid #334155;
    border-radius: 5px;
    padding: 0px 6px;
    min-height: 20px;
    max-height: 22px;
    color: #e2e8f0;
}
QListWidget#navList {
    background-color: #0b1220;
    border: 1px solid #24324d;
    border-radius: 10px;
    padding: 6px;
    outline: none;
}
QListWidget#navList::item {
    padding: 10px 12px;
    margin: 2px 0;
    border-radius: 7px;
    color: #94a3b8;
    font-weight: 600;
}
QListWidget#navList::item:hover {
    background-color: #162036;
    color: #e2e8f0;
}
QListWidget#navList::item:selected {
    background-color: #1e293b;
    color: #38bdf8;
    border-left: 3px solid #2dd4bf;
}
QFrame#pagePanel {
    border: 1px solid #24324d;
    border-radius: 10px;
    background-color: #131d33;
}
QProgressBar {
    border: 1px solid #334155;
    border-radius: 6px;
    background-color: #1e293b;
    text-align: center;
    height: 20px;
    font-weight: bold;
}
QProgressBar::chunk {
    background-color: #2dd4bf;
    border-radius: 5px;
}
QSlider::groove:horizontal {
    height: 6px;
    background: #24324d;
    border-radius: 3px;
}
QSlider::handle:horizontal {
    background: #38bdf8;
    width: 16px;
    height: 16px;
    margin: -5px 0;
    border-radius: 8px;
}
"""

COLOR_PRESETS = [
    ("Aurora Teal", (45, 212, 191)),
    ("Aurora Sky", (56, 189, 248)),
    ("Aurora Violet", (168, 85, 247)),
    ("PS Blue", (0, 112, 243)),
    ("Crimson", (235, 45, 70)),
    ("Gold", (255, 185, 25)),
    ("White", (255, 255, 255)),
    ("Off", (0, 0, 0)),
]

DEFAULT_PROFILES: Dict[str, Dict[str, object]] = {
    "Default": {
        "rgb": [45, 212, 191],
        "brightness": 255,
        "player_leds": 1,
        "trigger_side": "both",
        "trigger_mode": "off",
        "trigger_pos": 2,
        "trigger_strength": 6,
        "rumble_atten": 0,
        "trigger_atten": 0,
    },
    "FPS": {
        "rgb": [235, 45, 70],
        "brightness": 220,
        "player_leds": 1,
        "trigger_side": "right",
        "trigger_mode": "weapon",
        "trigger_pos": 2,
        "trigger_strength": 7,
        "rumble_atten": 1,
        "trigger_atten": 0,
    },
    "Racing": {
        "rgb": [56, 189, 248],
        "brightness": 255,
        "player_leds": 3,
        "trigger_side": "both",
        "trigger_mode": "feedback",
        "trigger_pos": 1,
        "trigger_strength": 5,
        "rumble_atten": 0,
        "trigger_atten": 0,
    },
    "Night Mode": {
        "rgb": [168, 85, 247],
        "brightness": 65,
        "player_leds": 0,
        "trigger_side": "both",
        "trigger_mode": "off",
        "trigger_pos": 2,
        "trigger_strength": 4,
        "rumble_atten": 3,
        "trigger_atten": 2,
    },
}


DEFAULT_DEADZONES: Dict[str, Dict[str, object]] = {
    "L3": {"mode": "Advanced Deadzone", "deadzone": 10, "saturation": 100},
    "R3": {"mode": "Advanced Deadzone", "deadzone": 10, "saturation": 100},
    "L2": {"mode": "Simple Deadzone", "deadzone": 5, "saturation": 100},
    "R2": {"mode": "Simple Deadzone", "deadzone": 5, "saturation": 100},
}


def _adjust_stick(raw_x: int, raw_y: int, cfg: Dict[str, object]) -> Tuple[int, int, float, float, float, float]:
    """Return (adj_x_byte, adj_y_byte, raw_nx, raw_ny, adj_nx, adj_ny)."""
    rnx = max(-1.0, min(1.0, (raw_x - 127.5) / 127.5))
    rny = max(-1.0, min(1.0, (raw_y - 127.5) / 127.5))
    mode = str(cfg.get("mode", "Advanced Deadzone"))
    if mode == "Passthrough":
        return raw_x, raw_y, rnx, rny, rnx, rny

    dz = max(0.0, min(0.50, float(cfg.get("deadzone", 10)) / 100.0))  # type: ignore[arg-type]
    sat = max(dz + 0.05, min(1.0, float(cfg.get("saturation", 100)) / 100.0))  # type: ignore[arg-type]
    mag = math.hypot(rnx, rny)
    if mag <= dz or mag == 0.0:
        return 128, 128, rnx, rny, 0.0, 0.0

    if mode == "Simple Deadzone":
        anx, any_ = rnx, rny
    else:
        scaled = min(1.0, (mag - dz) / (sat - dz))
        anx = (rnx / mag) * scaled
        any_ = (rny / mag) * scaled

    ax = max(0, min(255, int(round(anx * 127.5 + 127.5))))
    ay = max(0, min(255, int(round(any_ * 127.5 + 127.5))))
    return ax, ay, rnx, rny, anx, any_


def _adjust_trigger(raw_val: int, cfg: Dict[str, object]) -> Tuple[int, float, float]:
    """Return (adj_byte, raw_ratio, adj_ratio)."""
    rr = max(0.0, min(1.0, raw_val / 255.0))
    mode = str(cfg.get("mode", "Simple Deadzone"))
    if mode == "Passthrough":
        return raw_val, rr, rr

    dz = max(0.0, min(0.50, float(cfg.get("deadzone", 5)) / 100.0))  # type: ignore[arg-type]
    sat = max(dz + 0.05, min(1.0, float(cfg.get("saturation", 100)) / 100.0))  # type: ignore[arg-type]
    if rr <= dz:
        return 0, rr, 0.0
    if mode == "Simple Deadzone":
        ar = rr
    else:
        ar = min(1.0, (rr - dz) / (sat - dz))
    return max(0, min(255, int(round(ar * 255.0)))), rr, ar


class DeadzonePreviewWidget(QWidget):
    """Live preview widget for Joystick and Trigger deadzone & saturation."""

    def __init__(self, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self.setMinimumSize(320, 125)
        self._target = "L3"
        self._dz = 0.10
        self._sat = 1.0
        self._mode = "Advanced Deadzone"
        self._raw = (0.0, 0.0)
        self._adj = (0.0, 0.0)

    def set_preview(
        self, target: str, mode: str, deadzone_pct: int, sat_pct: int, raw: Tuple[float, float], adj: Tuple[float, float]
    ) -> None:
        self._target = target
        self._mode = mode
        self._dz = deadzone_pct / 100.0
        self._sat = sat_pct / 100.0
        self._raw = raw
        self._adj = adj
        self.update()

    def paintEvent(self, event) -> None:  # type: ignore[override]
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)

        if self._target in ("L3", "R3"):
            cx, cy = 95.0, self.height() / 2.0
            r = 50.0
            # Full stick boundary
            p.setPen(QPen(QColor("#64748b"), 1.5))
            p.setBrush(QColor("#1e293b"))
            p.drawEllipse(QPointF(cx, cy), r, r)

            # Saturation / Range circle (green)
            sat_r = r * (1.0 if self._mode == "Passthrough" else self._sat)
            p.setPen(QPen(QColor("#10b981"), 1.5))
            p.setBrush(QColor(16, 185, 129, 45))
            p.drawEllipse(QPointF(cx, cy), sat_r, sat_r)

            # Deadzone circle (orange)
            if self._mode != "Passthrough" and self._dz > 0:
                dz_r = r * self._dz
                p.setPen(QPen(QColor("#f97316"), 1.2))
                p.setBrush(QColor(249, 115, 22, 65))
                p.drawEllipse(QPointF(cx, cy), dz_r, dz_r)

            # Raw input dot (white) and Adjusted input dot (blue)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor("#ffffff"))
            p.drawEllipse(QPointF(cx + self._raw[0] * r, cy + self._raw[1] * r), 4.0, 4.0)
            p.setBrush(QColor("#38bdf8"))
            p.drawEllipse(QPointF(cx + self._adj[0] * r, cy + self._adj[1] * r), 4.0, 4.0)

            # Legend
            lx = 175
            items = [
                ("#ffffff", "Controller Input"),
                ("#38bdf8", "Adjusted Input"),
                ("#f97316", "Deadzone"),
                ("#10b981", "Range"),
            ]
            for i, (col, text) in enumerate(items):
                yy = 26 + i * 20
                p.setPen(Qt.PenStyle.NoPen)
                p.setBrush(QColor(col))
                p.drawEllipse(QPointF(lx, yy), 4.5, 4.5)
                p.setPen(QColor("#e2e8f0"))
                p.drawText(lx + 12, yy + 4, text)
        else:
            # L2 / R2 horizontal trigger preview
            bx, by, bw, bh = 18.0, 44.0, self.width() - 36.0, 22.0
            p.setPen(QPen(QColor("#334155"), 1.5))
            p.setBrush(QColor("#1e293b"))
            p.drawRoundedRect(int(bx), int(by), int(bw), int(bh), 6, 6)

            if self._mode != "Passthrough":
                sat_w = bw * self._sat
                p.setPen(Qt.PenStyle.NoPen)
                p.setBrush(QColor(16, 185, 129, 55))
                p.drawRoundedRect(int(bx), int(by), int(sat_w), int(bh), 6, 6)

                dz_w = bw * self._dz
                p.setBrush(QColor(249, 115, 22, 85))
                p.drawRoundedRect(int(bx), int(by), int(dz_w), int(bh), 6, 6)

            adj_w = bw * self._adj[0]
            if adj_w > 1:
                p.setPen(Qt.PenStyle.NoPen)
                p.setBrush(QColor("#38bdf8"))
                p.drawRoundedRect(int(bx), int(by + 4), int(adj_w), int(bh - 8), 4, 4)

            raw_x = bx + self._raw[0] * bw
            p.setPen(QPen(QColor("#ffffff"), 2.0))
            p.drawLine(QPointF(raw_x, by - 3), QPointF(raw_x, by + bh + 3))

            p.setPen(QColor("#cbd5e1"))
            p.drawText(int(bx), int(by + bh + 22), f"Raw: {int(self._raw[0] * 100)}%   |   Adjusted: {int(self._adj[0] * 100)}%")


class _ControllerRingWidget(QWidget):
    """Compact circular status ring with outlined DualSense icon matching the main view."""

    def __init__(self, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self.setFixedSize(26, 26)
        self._ring_color = QColor("#22c55e")
        self._connected = True
        self._kind = "dualsense"

    def set_status(self, ring_color: QColor, connected: bool, kind: str = "dualsense") -> None:
        self._ring_color = ring_color
        self._connected = connected
        self._kind = kind
        self.update()

    def paintEvent(self, event) -> None:  # type: ignore[override]
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        cx, cy = self.width() / 2.0, self.height() / 2.0
        r = 10.5

        p.setPen(QPen(self._ring_color, 1.8))
        p.setBrush(QColor("#0b1220"))
        p.drawEllipse(QPointF(cx, cy), r, r)

        if self._kind == "xbox":
            p.setPen(QPen(QColor("#4ade80"), 2.0, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
            p.drawLine(QPointF(cx - 4.2, cy - 4.2), QPointF(cx + 4.2, cy + 4.2))
            p.drawLine(QPointF(cx + 4.2, cy - 4.2), QPointF(cx - 4.2, cy + 4.2))
            return

        # Draw mini outlined DualSense matching the main DualSenseWidget
        p.save()
        p.translate(cx - 7.0, cy - 5.0)
        p.scale(14.0 / 520.0, 14.0 / 520.0)
        p.translate(-40.0, -75.0)

        body = QPainterPath()
        body.moveTo(115, 82)
        body.quadTo(300, 68, 485, 82)
        body.cubicTo(545, 95, 565, 240, 540, 328)
        body.cubicTo(525, 365, 470, 362, 448, 315)
        body.lineTo(410, 252)
        body.quadTo(300, 265, 190, 252)
        body.lineTo(152, 315)
        body.cubicTo(130, 362, 75, 365, 60, 328)
        body.cubicTo(35, 240, 55, 95, 115, 82)
        body.closeSubpath()

        p.setPen(QPen(QColor("#e2e8f0"), 22.0))
        p.setBrush(QColor("#1e293b"))
        p.drawPath(body)

        # Touchpad & sticks
        p.setPen(QPen(QColor("#38bdf8"), 16.0))
        p.setBrush(QColor("#0f172a"))
        p.drawRoundedRect(QRectF(212, 90, 176, 82), 14, 14)

        p.setPen(QPen(QColor("#cbd5e1"), 16.0))
        p.drawEllipse(QPointF(218, 212), 26, 26)
        p.drawEllipse(QPointF(382, 212), 26, 26)
        p.restore()


class ControllerCard(QFrame):
    """Top-bar controller status card with ring icon, profile, battery, and power-off."""

    clicked = pyqtSignal(str)
    power_off_requested = pyqtSignal(str)
    make_player1_requested = pyqtSignal(str)

    def __init__(self, device: Optional[ControllerDevice], profile_name: str, selected: bool, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self._serial = device.serial if device else ""
        self._kind = device.kind if device else "dualsense"
        self._connection = device.connection if device else ""
        self._player_num = device.player_num if device else None
        self.setCursor(Qt.CursorShape.PointingHandCursor if device else Qt.CursorShape.ArrowCursor)
        self.setMinimumWidth(250)
        self.setMaximumWidth(295)
        self.setFixedHeight(48)

        border_col = "#38bdf8" if selected else "#24324d"
        bg_col = "#131d33" if selected else "#0f172a"
        self.setStyleSheet(
            f"ControllerCard {{ background-color: {bg_col}; border: 1px solid {border_col}; border-radius: 9px; }}"
        )

        row = QHBoxLayout(self)
        row.setContentsMargins(6, 5, 8, 5)
        row.setSpacing(7)

        accent = QFrame()
        accent.setFixedSize(3, 24)
        accent.setStyleSheet(
            f"background-color: {'#a855f7' if selected else 'transparent'}; border-radius: 1px;"
        )
        row.addWidget(accent)

        self.ring = _ControllerRingWidget()
        row.addWidget(self.ring)

        info_col = QVBoxLayout()
        info_col.setSpacing(0)
        info_col.setContentsMargins(0, 0, 0, 0)

        title_row = QHBoxLayout()
        title_row.setContentsMargins(0, 0, 0, 0)
        title_row.setSpacing(5)

        self.title_lbl = QLabel(device.name if device else "No Controller Connected")
        self.title_lbl.setStyleSheet("font-size: 11px; font-weight: bold; color: #f8fafc;")
        title_row.addWidget(self.title_lbl)

        self.player_badge = QLabel(f"P{self._player_num}" if self._player_num else "")
        self.player_badge.setFixedHeight(14)
        p_bg = "#0284c7" if self._player_num == 1 else "#334155"
        p_fg = "#f8fafc" if self._player_num == 1 else "#cbd5e1"
        self.player_badge.setStyleSheet(
            f"font-size: 9px; font-weight: bold; color: {p_fg}; background-color: {p_bg}; "
            "border-radius: 4px; padding: 0px 4px;"
        )
        self.player_badge.setVisible(self._player_num is not None)
        if self._player_num is not None:
            self.player_badge.setToolTip("Player slot (right-click card to reorder Bluetooth controllers)")
        title_row.addWidget(self.player_badge)
        title_row.addStretch()
        info_col.addLayout(title_row)

        self.profile_lbl = QLabel(profile_name if device else "Connect via Bluetooth or USB")
        self.profile_lbl.setStyleSheet("font-size: 10px; font-weight: 600; color: #c084fc;")
        info_col.addWidget(self.profile_lbl)

        meta_row = QHBoxLayout()
        meta_row.setContentsMargins(0, 0, 0, 0)
        meta_row.setSpacing(6)

        self.meta_lbl = QLabel("")
        self.meta_lbl.setStyleSheet("font-size: 9px; color: #94a3b8; font-family: monospace;")
        meta_row.addWidget(self.meta_lbl)

        self.batt_bar = QProgressBar()
        self.batt_bar.setRange(0, 100)
        self.batt_bar.setValue(0)
        self.batt_bar.setTextVisible(True)
        self.batt_bar.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.batt_bar.setFormat("--%")
        self.batt_bar.setFixedSize(56, 13)
        meta_row.addWidget(self.batt_bar, alignment=Qt.AlignmentFlag.AlignVCenter)
        meta_row.addStretch()

        info_col.addLayout(meta_row)

        row.addLayout(info_col, stretch=1)

        self.power_btn = QPushButton("⏻")
        self.power_btn.setFixedSize(24, 24)
        self.power_btn.setToolTip("Power Off Controller (Bluetooth)")
        self.power_btn.setStyleSheet(
            "QPushButton { background-color: #1e293b; border: 1px solid #334155; border-radius: 6px; "
            "color: #f43f5e; font-size: 11px; padding: 0px; }"
            "QPushButton:hover { background-color: #3b1725; border-color: #f43f5e; }"
            "QPushButton:disabled { color: #475569; border-color: #1e293b; }"
        )
        self.power_btn.clicked.connect(lambda: self.power_off_requested.emit(self._serial))
        row.addWidget(self.power_btn)

        if device is not None:
            self.update_status(device.battery_level, device.battery_status, device.connection, profile_name)
        else:
            self.ring.set_status(QColor("#475569"), False)
            self.meta_lbl.setText("Waiting for controller...")
            self.batt_bar.setVisible(False)
            self.power_btn.setEnabled(False)

    def update_status(self, level: Optional[int], status: str, connection: str, profile_name: str) -> None:
        self.profile_lbl.setText(profile_name)
        if level is None:
            ring_col = QColor("#38bdf8")
            batt_txt = "--%"
            self.batt_bar.setValue(0)
        elif level <= 20:
            ring_col = QColor("#ef4444")
            batt_txt = f"{level}%"
            self.batt_bar.setValue(level)
        elif level <= 50:
            ring_col = QColor("#eab308")
            batt_txt = f"{level}%"
            self.batt_bar.setValue(level)
        else:
            ring_col = QColor("#22c55e")
            batt_txt = f"{level}%"
            self.batt_bar.setValue(level)

        self.batt_bar.setVisible(level is not None)
        self.batt_bar.setFormat(f"{charge_icon}{batt_txt}" if (charge_icon := ("⚡ " if status in ("charging", "full") else "")) else batt_txt)
        self.batt_bar.setStyleSheet(
            f"QProgressBar {{ border: 1px solid #334155; border-radius: 4px; background: #0b1220; "
            f"height: 13px; margin: 0px; padding: 0px; font-size: 9px; font-weight: bold; color: #f8fafc; text-align: center; }}"
            f"QProgressBar::chunk {{ background-color: {ring_col.name()}; border-radius: 3px; }}"
        )

        self.ring.set_status(ring_col, True, self._kind)
        conn_icon = "ᛒ BT" if connection.lower() == "bluetooth" else ("Adapter" if "adapter" in connection.lower() else "USB")
        self.meta_lbl.setText(f"{self._serial.upper()}  •  {conn_icon}")
        self.power_btn.setEnabled(connection.lower() == "bluetooth")

    def mousePressEvent(self, event) -> None:  # type: ignore[override]
        if self._serial and event.button() == Qt.MouseButton.LeftButton:
            self.clicked.emit(self._serial)
        super().mousePressEvent(event)

    def contextMenuEvent(self, event) -> None:  # type: ignore[override]
        if not self._serial or self._connection.lower() != "bluetooth":
            return
        menu = QMenu(self)
        act = menu.addAction("Set as Player 1 (Reconnect Bluetooth)")
        if self._player_num == 1:
            act.setEnabled(False)
            act.setText("Already Player 1")
        chosen = menu.exec(event.globalPos())
        if chosen is act:
            self.make_player1_requested.emit(self._serial)


class TiltBubbleWidget(QWidget):
    """2D spirit-level / tilt visualizer driven by DualSense accelerometer axes."""

    def __init__(self, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self.setFixedSize(140, 140)
        self._nx = 0.0
        self._ny = 0.0

    def set_accel(self, ax: int, ay: int, az: int) -> None:
        # 8192 raw units ~= 1g; clamp to [-1g, 1g]
        self._nx = max(-1.0, min(1.0, ax / 8192.0))
        self._ny = max(-1.0, min(1.0, -az / 8192.0))
        self.update()

    def paintEvent(self, event) -> None:  # type: ignore[override]
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        cx, cy = self.width() / 2.0, self.height() / 2.0
        r = 60.0

        p.setPen(QPen(QColor("#334155"), 2.0))
        p.setBrush(QColor("#0f172a"))
        p.drawEllipse(QPointF(cx, cy), r, r)

        p.setPen(QPen(QColor("#24324d"), 1.0))
        p.drawLine(QPointF(cx - r + 6, cy), QPointF(cx + r - 6, cy))
        p.drawLine(QPointF(cx, cy - r + 6), QPointF(cx, cy + r - 6))
        p.drawEllipse(QPointF(cx, cy), 14, 14)

        bx = cx + self._nx * (r - 14)
        by = cy + self._ny * (r - 14)
        p.setPen(QPen(QColor("#5eead4"), 1.5))
        p.setBrush(QColor("#38bdf8"))
        p.drawEllipse(QPointF(bx, by), 9, 9)


class MainWindow(QMainWindow):
    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle("Horizon Controller Manager")
        if LOGO_PATH.exists():
            self.setWindowIcon(QIcon(str(LOGO_PATH)))
        self.resize(1140, 690)
        self.setStyleSheet(DARK_STYLESHEET)

        self._devices: List[ControllerDevice] = []
        self._active_device: Optional[ControllerDevice] = None
        self._active_profile_name = "Default Profile"
        self._cards: Dict[str, ControllerCard] = {}
        self._dz_target = "L3"
        self._last_raw_input = InputState()
        self._reader: Optional[EvdevReaderWorker] = None
        self._last_activity_ts: float = time.monotonic()
        self._auto_off_triggered = False
        self._low_battery_notified = False
        self._last_mic_battery_state: Optional[str] = None
        self._aurora_phase = 0.0
        self._dsu = DsuServer()
        self._remapper = VirtualRemapper()
        self._update_worker: Optional[UpdateCheckWorker] = None
        self._tray: Optional[QSystemTrayIcon] = None
        self._tray_battery_act: Optional[QAction] = None
        self._tray_devices_menu: Optional[QMenu] = None
        self._tray_profiles_menu: Optional[QMenu] = None

        self._settings: Dict[str, object] = self._load_settings()
        self._current_rgb = list(self._settings.get("rgb", [45, 212, 191]))  # type: ignore[arg-type]

        self._build_ui()
        self._apply_window_icon()
        self._setup_tray()
        self._setup_timers()
        self._sync_dsu_server()
        self.refresh_devices(apply_saved_color=True)
        QTimer.singleShot(250, self._check_led_permissions_startup)
        if bool(self._settings.get("check_updates_on_startup", True)):
            QTimer.singleShot(1500, lambda: self._check_for_updates(silent=True))

    def _load_settings(self) -> Dict[str, object]:
        defaults: Dict[str, object] = {
            "rgb": [45, 212, 191],
            "brightness": 255,
            "player_leds": 1,
            "mic_led": "off",
            "auto_off_enabled": True,
            "auto_off_minutes": 15,
            "minimize_to_tray": True,
            "start_minimized": True,
            "tray_icon_style": "white",
            "tray_custom_icon": "",
            "low_battery_notify": True,
            "low_battery_threshold": 20,
            "battery_color_mode": False,
            "mic_battery_mode": False,
            "horizon_aurora_mode": False,
            "dsu_enabled": True,
            "dsu_host": "127.0.0.1",
            "dsu_port": 26760,
            "check_updates_on_startup": True,
            "per_controller": {},
            "deadzones": deepcopy(DEFAULT_DEADZONES),
            "profiles": dict(DEFAULT_PROFILES),
        }
        try:
            if CONFIG_PATH.exists():
                data = json.loads(CONFIG_PATH.read_text())
                if isinstance(data, dict):
                    defaults.update(data)
        except Exception:
            pass
        return defaults

    def _save_settings(self) -> None:
        try:
            CONFIG_PATH.parent.mkdir(parents=True, exist_ok=True)
            CONFIG_PATH.write_text(json.dumps(self._settings, indent=2))
        except Exception:
            pass

    def _build_ui(self) -> None:
        root = QWidget()
        self.setCentralWidget(root)
        main_layout = QVBoxLayout(root)
        main_layout.setSpacing(12)
        main_layout.setContentsMargins(14, 14, 14, 14)

        # --- Top Bar ---
        top_bar = QHBoxLayout()
        top_bar.setSpacing(10)

        brand_col = QHBoxLayout()
        if LOGO_PATH.exists():
            logo_lbl = QLabel()
            logo_lbl.setPixmap(QIcon(str(LOGO_PATH)).pixmap(34, 34))
            brand_col.addWidget(logo_lbl)
        title_lbl = QLabel("<b>Horizon<br>Controller Manager</b>")
        title_lbl.setStyleSheet("font-size: 13px; color: #f8fafc; margin-right: 6px;")
        brand_col.addWidget(title_lbl)
        top_bar.addLayout(brand_col)

        self.cards_layout = QHBoxLayout()
        self.cards_layout.setSpacing(10)
        top_bar.addLayout(self.cards_layout, stretch=1)

        refresh_btn = QPushButton("Refresh")
        refresh_btn.clicked.connect(lambda: self.refresh_devices(apply_saved_color=True))
        top_bar.addWidget(refresh_btn)

        main_layout.addLayout(top_bar)

        # --- Content Split ---
        content = QHBoxLayout()
        content.setSpacing(14)

        # Left: Visualizer + Telemetry
        left_panel = QVBoxLayout()
        viz_group = QGroupBox("Live Input Tester (Buttons, Sticks, Triggers, Touchpad)")
        viz_layout = QVBoxLayout(viz_group)

        self.controller_widget = DualSenseWidget()
        self.controller_widget.set_lightbar_color(*self._current_rgb)
        viz_layout.addWidget(self.controller_widget, stretch=1)

        self.telem_panel = QWidget()
        telem_box = QVBoxLayout(self.telem_panel)
        telem_box.setContentsMargins(0, 0, 0, 0)
        telem_box.setSpacing(4)

        telem_row = QHBoxLayout()
        self.telem_label = QLabel("LS: (128, 128)  RS: (128, 128)  L2: 0  R2: 0")
        self.telem_label.setStyleSheet("color: #9aa5bc; font-family: monospace; font-size: 11px;")
        self.telem_label.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Fixed)
        telem_row.addWidget(self.telem_label, stretch=1)

        rumble_left_btn = QPushButton("L")
        rumble_left_btn.setToolTip("Test Left (Strong) Rumble Motor")
        rumble_left_btn.setObjectName("presetBtn")
        rumble_left_btn.clicked.connect(lambda: self._on_test_rumble(left=True, right=False, label="Left"))
        telem_row.addWidget(rumble_left_btn)

        rumble_right_btn = QPushButton("R")
        rumble_right_btn.setToolTip("Test Right (Weak) Rumble Motor")
        rumble_right_btn.setObjectName("presetBtn")
        rumble_right_btn.clicked.connect(lambda: self._on_test_rumble(left=False, right=True, label="Right"))
        telem_row.addWidget(rumble_right_btn)

        rumble_btn = QPushButton("Test Rumble")
        rumble_btn.clicked.connect(lambda: self._on_test_rumble())
        telem_row.addWidget(rumble_btn)
        telem_box.addLayout(telem_row)

        drift_row = QHBoxLayout()
        self.drift_label = QLabel("LS Drift: 0.0% | RS Drift: 0.0%")
        self.drift_label.setStyleSheet("color: #94a3b8; font-family: monospace; font-size: 11px;")
        self.drift_label.setFixedWidth(238)
        drift_row.addWidget(self.drift_label)

        self.poll_label = QLabel("| Poll: -- Hz")
        self.poll_label.setStyleSheet("color: #38bdf8; font-family: monospace; font-size: 11px;")
        self.poll_label.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Fixed)
        drift_row.addWidget(self.poll_label, stretch=1)

        self.circularity_cb = QCheckBox("Circularity Trace")
        self.circularity_cb.toggled.connect(self.controller_widget.set_circularity_mode)
        drift_row.addWidget(self.circularity_cb)

        clear_trace_btn = QPushButton("Clear")
        clear_trace_btn.clicked.connect(self.controller_widget.clear_circularity)
        drift_row.addWidget(clear_trace_btn)
        telem_box.addLayout(drift_row)

        rumble_row = QHBoxLayout()
        rumble_lbl = QLabel("Rumble Intensity:")
        rumble_lbl.setStyleSheet("color: #94a3b8; font-size: 11px;")
        rumble_row.addWidget(rumble_lbl)

        self.rumble_intensity_slider = QSlider(Qt.Orientation.Horizontal)
        self.rumble_intensity_slider.setRange(10, 100)
        self.rumble_intensity_slider.setValue(75)
        self.rumble_intensity_slider.setFixedWidth(120)
        self.rumble_intensity_slider.valueChanged.connect(
            lambda v: self.rumble_intensity_lbl.setText(f"{v}%")
        )
        rumble_row.addWidget(self.rumble_intensity_slider)

        self.rumble_intensity_lbl = QLabel("75%")
        self.rumble_intensity_lbl.setFixedWidth(34)
        self.rumble_intensity_lbl.setStyleSheet("color: #cbd5e1; font-family: monospace; font-size: 11px;")
        rumble_row.addWidget(self.rumble_intensity_lbl)

        dur_lbl = QLabel("Duration:")
        dur_lbl.setStyleSheet("color: #94a3b8; font-size: 11px; margin-left: 8px;")
        rumble_row.addWidget(dur_lbl)

        self.rumble_duration_combo = QComboBox()
        self.rumble_duration_combo.addItem("Short (200 ms)", 200)
        self.rumble_duration_combo.addItem("Medium (500 ms)", 500)
        self.rumble_duration_combo.addItem("Long (1500 ms)", 1500)
        self.rumble_duration_combo.setCurrentIndex(1)
        rumble_row.addWidget(self.rumble_duration_combo)
        rumble_row.addStretch()

        self.touch_label = QLabel("Touch: --")
        self.touch_label.setStyleSheet("color: #94a3b8; font-family: monospace; font-size: 11px;")
        self.touch_label.setFixedWidth(130)
        self.touch_label.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        rumble_row.addWidget(self.touch_label)
        telem_box.addLayout(rumble_row)

        viz_layout.addWidget(self.telem_panel)

        left_panel.addWidget(viz_group)
        content.addLayout(left_panel, stretch=3)

        # Right: Vertical Navigation Sidebar + Stacked Pages
        right_panel = QHBoxLayout()
        right_panel.setSpacing(10)

        self.nav_list = QListWidget()
        self.nav_list.setObjectName("navList")
        self.nav_list.setFixedWidth(164)
        self.nav_list.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)

        self.page_stack = QStackedWidget()
        page_frame = QFrame()
        page_frame.setObjectName("pagePanel")
        page_frame.setMinimumWidth(445)
        page_layout = QVBoxLayout(page_frame)
        page_layout.setContentsMargins(6, 6, 6, 6)
        page_layout.addWidget(self.page_stack)

        pages = [
            ("Colors & LEDs", self._build_colors_tab()),
            ("Triggers", self._build_triggers_tab()),
            ("Deadzones", self._build_deadzones_tab()),
            ("Remapping", self._build_remapping_tab()),
            ("Audio & Mic", self._build_audio_tab()),
            ("Motion", self._build_motion_tab()),
            ("Profiles", self._build_profiles_tab()),
            ("Power & Auto-Off", self._build_power_tab()),
            ("Options", self._build_options_tab()),
            ("About", self._build_about_tab()),
        ]
        for label, widget in pages:
            self.nav_list.addItem(QListWidgetItem(label))
            self.page_stack.addWidget(widget)

        self.nav_list.currentRowChanged.connect(self.page_stack.setCurrentIndex)
        self.nav_list.setCurrentRow(0)

        right_panel.addWidget(self.nav_list)
        right_panel.addWidget(page_frame, stretch=1)
        content.addLayout(right_panel, stretch=2)

        main_layout.addLayout(content)

        # Status bar
        self.statusBar().showMessage("Ready")

    def _build_colors_tab(self) -> QWidget:
        tab = QWidget()
        layout = QVBoxLayout(tab)
        layout.setSpacing(12)

        # LED Permissions / udev status banner
        self.udev_banner = QFrame()
        self.udev_banner.setStyleSheet(
            "background-color: #2c2416; border: 1px solid #8a6420; border-radius: 8px; padding: 6px;"
        )
        banner_layout = QHBoxLayout(self.udev_banner)
        banner_layout.setContentsMargins(10, 6, 10, 6)
        self.udev_status_lbl = QLabel("LED udev rules not installed — hardware colors require sysfs permissions.")
        self.udev_status_lbl.setWordWrap(True)
        self.udev_status_lbl.setStyleSheet("border: none; color: #f0c674; font-weight: 600;")
        banner_layout.addWidget(self.udev_status_lbl, stretch=1)

        self.install_udev_btn = QPushButton("Install udev Rules...")
        self.install_udev_btn.setObjectName("primaryBtn")
        self.install_udev_btn.clicked.connect(self._on_install_udev_rules)
        banner_layout.addWidget(self.install_udev_btn)
        layout.addWidget(self.udev_banner)

        # Lightbar Color
        lb_group = QGroupBox("Lightbar Color")
        lb_layout = QVBoxLayout(lb_group)

        swatch_row = QHBoxLayout()
        self.color_swatch = QFrame()
        self.color_swatch.setFixedSize(44, 30)
        self._update_swatch()
        swatch_row.addWidget(self.color_swatch)

        pick_btn = QPushButton("Choose Custom Color...")
        pick_btn.setObjectName("primaryBtn")
        pick_btn.clicked.connect(self._on_pick_color)
        swatch_row.addWidget(pick_btn)

        lb_off_btn = QPushButton("Turn Off")
        lb_off_btn.clicked.connect(lambda: self._on_preset_color((0, 0, 0)))
        swatch_row.addWidget(lb_off_btn)
        lb_layout.addLayout(swatch_row)

        self.horizon_aurora_btn = QPushButton("Horizon Logo Color Scheme (Animated Cycle)")
        self.horizon_aurora_btn.setCheckable(True)
        self.horizon_aurora_btn.setChecked(bool(self._settings.get("horizon_aurora_mode", False)))
        self.horizon_aurora_btn.toggled.connect(self._on_horizon_aurora_toggled)
        lb_layout.addWidget(self.horizon_aurora_btn)

        # Presets grid
        presets_row1 = QHBoxLayout()
        presets_row2 = QHBoxLayout()
        for idx, (name, rgb) in enumerate(COLOR_PRESETS):
            btn = QPushButton(name)
            btn.setObjectName("presetBtn")
            btn.clicked.connect(lambda _checked=False, c=rgb: self._on_preset_color(c))
            (presets_row1 if idx < 4 else presets_row2).addWidget(btn)
        lb_layout.addLayout(presets_row1)
        lb_layout.addLayout(presets_row2)

        # Brightness slider
        bright_row = QHBoxLayout()
        bright_row.addWidget(QLabel("Brightness:"))
        self.brightness_slider = QSlider(Qt.Orientation.Horizontal)
        self.brightness_slider.setRange(0, 255)
        self.brightness_slider.setValue(int(self._settings.get("brightness", 255)))  # type: ignore[arg-type]
        self.brightness_slider.valueChanged.connect(self._on_brightness_changed)
        bright_row.addWidget(self.brightness_slider)
        self.brightness_val_lbl = QLabel(str(self.brightness_slider.value()))
        self.brightness_val_lbl.setFixedWidth(32)
        bright_row.addWidget(self.brightness_val_lbl)
        lb_layout.addLayout(bright_row)

        layout.addWidget(lb_group)

        # Player & Mic LEDs
        self.leds_group = QGroupBox("Player && Microphone LEDs")
        form = QFormLayout(self.leds_group)

        self.player_leds_combo = QComboBox()
        for i in range(8):
            label = "Off (0)" if i == 0 else f"Pattern {i}"
            self.player_leds_combo.addItem(label, i)
        saved_player = int(self._settings.get("player_leds", 1))  # type: ignore[arg-type]
        self.player_leds_combo.setCurrentIndex(saved_player)
        self.player_leds_combo.currentIndexChanged.connect(self._on_player_leds_changed)
        form.addRow("Player LEDs:", self.player_leds_combo)

        self.mic_led_combo = QComboBox()
        self.mic_led_combo.addItems(["off", "on", "pulse"])
        self.mic_led_combo.setCurrentText(str(self._settings.get("mic_led", "off")))
        self.mic_led_combo.currentTextChanged.connect(self._on_mic_led_changed)
        form.addRow("Mic LED:", self.mic_led_combo)

        layout.addWidget(self.leds_group)
        layout.addStretch()
        return tab

    def _build_triggers_tab(self) -> QWidget:
        tab = QWidget()
        layout = QVBoxLayout(tab)
        layout.setSpacing(12)

        info_lbl = QLabel(
            "Test DualSense adaptive trigger resistance & feedback effects, then pull L2/R2 to feel and see them."
        )
        info_lbl.setWordWrap(True)
        info_lbl.setStyleSheet("color: #9aa5bc;")
        layout.addWidget(info_lbl)

        trig_group = QGroupBox("Adaptive Trigger Effect")
        form = QFormLayout(trig_group)

        self.trig_side_combo = QComboBox()
        self.trig_side_combo.addItems(["both", "left", "right"])
        form.addRow("Target Trigger:", self.trig_side_combo)

        self.trig_mode_combo = QComboBox()
        self.trig_mode_combo.addItems(["off", "feedback", "weapon", "bow", "vibration"])
        form.addRow("Effect Mode:", self.trig_mode_combo)

        self.trig_pos_slider = QSlider(Qt.Orientation.Horizontal)
        self.trig_pos_slider.setRange(0, 9)
        self.trig_pos_slider.setValue(2)
        form.addRow("Start Position (0-9):", self.trig_pos_slider)

        self.trig_strength_slider = QSlider(Qt.Orientation.Horizontal)
        self.trig_strength_slider.setRange(1, 8)
        self.trig_strength_slider.setValue(6)
        form.addRow("Strength (1-8):", self.trig_strength_slider)

        layout.addWidget(trig_group)

        btn_row = QHBoxLayout()
        apply_btn = QPushButton("Apply Trigger Effect")
        apply_btn.setObjectName("primaryBtn")
        apply_btn.clicked.connect(self._on_apply_trigger)
        btn_row.addWidget(apply_btn)

        reset_btn = QPushButton("Reset Triggers (Off)")
        reset_btn.clicked.connect(self._on_reset_trigger)
        btn_row.addWidget(reset_btn)
        layout.addLayout(btn_row)

        layout.addStretch()
        return tab

    def _build_deadzones_tab(self) -> QWidget:
        tab = QWidget()
        layout = QVBoxLayout(tab)
        layout.setSpacing(10)

        sub_row = QHBoxLayout()
        self.dz_target_btns: Dict[str, QPushButton] = {}
        for key, label in (("L3", "Left Stick"), ("R3", "Right Stick"), ("L2", "L2"), ("R2", "R2")):
            btn = QPushButton(label)
            btn.setCheckable(True)
            btn.setObjectName("presetBtn")
            btn.clicked.connect(lambda _c=False, k=key: self._select_dz_target(k))
            self.dz_target_btns[key] = btn
            sub_row.addWidget(btn)
        layout.addLayout(sub_row)

        mode_group = QGroupBox("Adjustment Mode")
        mode_layout = QHBoxLayout(mode_group)
        mode_layout.addWidget(QLabel("Mode:"))
        self.dz_mode_combo = QComboBox()
        self.dz_mode_combo.addItems(["Passthrough", "Simple Deadzone", "Advanced Deadzone"])
        self.dz_mode_combo.currentTextChanged.connect(self._on_dz_changed)
        mode_layout.addWidget(self.dz_mode_combo, stretch=1)
        layout.addWidget(mode_group)

        prev_group = QGroupBox("Adjustment Preview")
        prev_layout = QVBoxLayout(prev_group)
        self.deadzone_preview = DeadzonePreviewWidget()
        prev_layout.addWidget(self.deadzone_preview)
        layout.addWidget(prev_group)

        tune_group = QGroupBox("Deadzone && Saturation")
        tune_form = QFormLayout(tune_group)

        dz_row = QHBoxLayout()
        self.dz_slider = QSlider(Qt.Orientation.Horizontal)
        self.dz_slider.setRange(0, 50)
        self.dz_slider.valueChanged.connect(self._on_dz_changed)
        self.dz_val_lbl = QLabel("10%")
        self.dz_val_lbl.setFixedWidth(42)
        dz_row.addWidget(self.dz_slider)
        dz_row.addWidget(self.dz_val_lbl)
        tune_form.addRow("Deadzone:", dz_row)

        sat_row = QHBoxLayout()
        self.sat_slider = QSlider(Qt.Orientation.Horizontal)
        self.sat_slider.setRange(50, 100)
        self.sat_slider.valueChanged.connect(self._on_dz_changed)
        self.sat_val_lbl = QLabel("1.00")
        self.sat_val_lbl.setFixedWidth(42)
        sat_row.addWidget(self.sat_slider)
        sat_row.addWidget(self.sat_val_lbl)
        tune_form.addRow("Saturation:", sat_row)

        layout.addWidget(tune_group)

        uinput_group = QGroupBox("System-Wide Virtual Controller (uinput)")
        uinput_layout = QVBoxLayout(uinput_group)

        self.uinput_cb = QCheckBox("Apply Deadzones && Remapping System-Wide (Virtual Controller)")
        self.uinput_cb.toggled.connect(self._on_uinput_toggled)
        uinput_layout.addWidget(self.uinput_cb)

        self.swap_ab_xy_cb = QCheckBox("Swap A/B && X/Y (Nintendo ↔ Xbox layout)")
        self.swap_ab_xy_cb.setChecked(bool(self._settings.get("swap_ab_xy", False)))
        self.swap_ab_xy_cb.toggled.connect(self._on_swap_ab_xy_toggled)
        self._remapper.set_swap_ab_xy(self.swap_ab_xy_cb.isChecked())
        uinput_layout.addWidget(self.swap_ab_xy_cb)

        self.uinput_status_lbl = QLabel("Off — creates a virtual Xbox 360 gamepad when enabled")
        self.uinput_status_lbl.setStyleSheet("color: #94a3b8; font-size: 11px;")
        self.uinput_status_lbl.setWordWrap(True)
        uinput_layout.addWidget(self.uinput_status_lbl)

        layout.addWidget(uinput_group)
        layout.addStretch()

        self._select_dz_target("L3")
        return tab

    def _get_remap_settings(self) -> Dict[str, object]:
        rm = self._settings.setdefault("remapping", {})
        if not isinstance(rm, dict):
            rm = {}
            self._settings["remapping"] = rm
        rm.setdefault("base", {})
        rm.setdefault("shift", {})
        rm.setdefault("shift_button", "")
        rm.setdefault("macros", {})
        return rm

    def _build_remapping_tab(self) -> QWidget:
        tab = QWidget()
        layout = QVBoxLayout(tab)
        layout.setSpacing(10)

        rm = self._get_remap_settings()

        top_group = QGroupBox("Virtual Controller && Shift Layer")
        top_layout = QVBoxLayout(top_group)

        self.remap_uinput_cb = QCheckBox("Enable Virtual Controller (uinput) for Remaps && Macros")
        self.remap_uinput_cb.toggled.connect(self._on_uinput_toggled)
        top_layout.addWidget(self.remap_uinput_cb)

        layer_row = QHBoxLayout()
        layer_row.addWidget(QLabel("Edit Layer:"))
        self.remap_layer_combo = QComboBox()
        self.remap_layer_combo.addItem("Base Layer", "base")
        self.remap_layer_combo.addItem("Shift Layer", "shift")
        self.remap_layer_combo.currentIndexChanged.connect(self._refresh_remap_combos)
        layer_row.addWidget(self.remap_layer_combo)

        layer_row.addWidget(QLabel("Shift Button:"))
        self.shift_btn_combo = QComboBox()
        self.shift_btn_combo.addItem("None", "")
        for key, lbl, _code in SOURCE_BUTTONS:
            if key in ("l1", "r1", "create", "options", "l3", "r3"):
                self.shift_btn_combo.addItem(lbl, key)
        idx = self.shift_btn_combo.findData(str(rm.get("shift_button", "")))
        if idx >= 0:
            self.shift_btn_combo.setCurrentIndex(idx)
        self.shift_btn_combo.currentIndexChanged.connect(self._on_shift_btn_changed)
        layer_row.addWidget(self.shift_btn_combo)

        reset_layer_btn = QPushButton("Reset Layer")
        reset_layer_btn.setObjectName("presetBtn")
        reset_layer_btn.clicked.connect(self._on_reset_remap_layer)
        layer_row.addWidget(reset_layer_btn)
        top_layout.addLayout(layer_row)
        layout.addWidget(top_group)

        map_group = QGroupBox("Button Mappings")
        map_grid = QGridLayout(map_group)
        map_grid.setSpacing(6)
        self._remap_combos: Dict[str, QComboBox] = {}
        for i, (key, lbl, _code) in enumerate(SOURCE_BUTTONS):
            r = i // 2
            c = (i % 2) * 2
            b_lbl = QLabel(f"{lbl}:")
            b_lbl.setStyleSheet("font-size: 11px;")
            cb = QComboBox()
            cb.currentIndexChanged.connect(lambda _idx, k=key: self._on_remap_combo_changed(k))
            self._remap_combos[key] = cb
            map_grid.addWidget(b_lbl, r, c)
            map_grid.addWidget(cb, r, c + 1)
        layout.addWidget(map_group)

        macro_group = QGroupBox("Macros (comma-separated keys / delays in ms)")
        macro_layout = QVBoxLayout(macro_group)
        m_row = QHBoxLayout()
        self.macro_name_edit = QLineEdit()
        self.macro_name_edit.setPlaceholderText("Macro name (e.g. Reload)")
        self.macro_name_edit.setFixedWidth(135)
        m_row.addWidget(self.macro_name_edit)

        self.macro_steps_edit = QLineEdit()
        self.macro_steps_edit.setPlaceholderText("Steps (e.g. KEY_E, 60, KEY_R)")
        m_row.addWidget(self.macro_steps_edit, stretch=1)

        save_m_btn = QPushButton("Save")
        save_m_btn.setObjectName("primaryBtn")
        save_m_btn.clicked.connect(self._on_save_macro)
        m_row.addWidget(save_m_btn)

        del_m_btn = QPushButton("Delete")
        del_m_btn.setObjectName("presetBtn")
        del_m_btn.clicked.connect(self._on_delete_macro)
        m_row.addWidget(del_m_btn)
        macro_layout.addLayout(m_row)

        self.macro_list_lbl = QLabel("")
        self.macro_list_lbl.setStyleSheet("color: #94a3b8; font-size: 11px;")
        self.macro_list_lbl.setWordWrap(True)
        macro_layout.addWidget(self.macro_list_lbl)
        layout.addWidget(macro_group)

        layout.addStretch()
        self._refresh_macro_ui()
        self._sync_remapper_config()
        return tab

    def _refresh_macro_ui(self) -> None:
        rm = self._get_remap_settings()
        macros = rm.get("macros", {})
        if not isinstance(macros, dict):
            macros = {}
        if macros:
            self.macro_list_lbl.setText(
                "Saved macros: " + ", ".join(f"{k} ({v})" for k, v in macros.items())
            )
        else:
            self.macro_list_lbl.setText("No saved macros yet. Add one above, then assign it to any button.")
        self._refresh_remap_combos()

    def _refresh_remap_combos(self) -> None:
        rm = self._get_remap_settings()
        layer = str(self.remap_layer_combo.currentData())
        layer_map = rm.get(layer, {})
        if not isinstance(layer_map, dict):
            layer_map = {}
        macros = rm.get("macros", {})
        if not isinstance(macros, dict):
            macros = {}

        options = list(GAMEPAD_TARGETS) + list(KEY_MOUSE_TARGETS) + [
            (f"Macro: {m_name}", f"macro:{m_name}") for m_name in macros.keys()
        ]
        for key, cb in self._remap_combos.items():
            cb.blockSignals(True)
            cb.clear()
            for lbl, val in options:
                cb.addItem(lbl, val)
            cur_val = str(layer_map.get(key, ""))
            idx = cb.findData(cur_val)
            cb.setCurrentIndex(idx if idx >= 0 else 0)
            cb.blockSignals(False)

    def _sync_remapper_config(self) -> None:
        rm = self._get_remap_settings()
        base = rm.get("base", {}) if isinstance(rm.get("base"), dict) else {}
        shift = rm.get("shift", {}) if isinstance(rm.get("shift"), dict) else {}
        macros = rm.get("macros", {}) if isinstance(rm.get("macros"), dict) else {}
        shift_btn = str(rm.get("shift_button", ""))
        self._remapper.configure_remapping(base, shift, shift_btn, macros)

    def _on_shift_btn_changed(self) -> None:
        rm = self._get_remap_settings()
        rm["shift_button"] = str(self.shift_btn_combo.currentData())
        self._sync_remapper_config()
        self._save_settings()

    def _on_remap_combo_changed(self, key: str) -> None:
        rm = self._get_remap_settings()
        layer = str(self.remap_layer_combo.currentData())
        layer_map = rm.setdefault(layer, {})
        if not isinstance(layer_map, dict):
            layer_map = {}
            rm[layer] = layer_map
        val = str(self._remap_combos[key].currentData())
        if val:
            layer_map[key] = val
        else:
            layer_map.pop(key, None)
        self._sync_remapper_config()
        self._save_settings()

    def _on_reset_remap_layer(self) -> None:
        rm = self._get_remap_settings()
        layer = str(self.remap_layer_combo.currentData())
        rm[layer] = {}
        self._refresh_remap_combos()
        self._sync_remapper_config()
        self._save_settings()

    def _on_save_macro(self) -> None:
        name = self.macro_name_edit.text().strip()
        steps = self.macro_steps_edit.text().strip()
        if not name or not steps:
            self.statusBar().showMessage("Enter both a macro name and steps (e.g. KEY_E, 60, KEY_R)")
            return
        rm = self._get_remap_settings()
        macros = rm.setdefault("macros", {})
        if isinstance(macros, dict):
            macros[name] = steps
        self.macro_name_edit.clear()
        self.macro_steps_edit.clear()
        self._refresh_macro_ui()
        self._sync_remapper_config()
        self._save_settings()
        self.statusBar().showMessage(f"Saved macro '{name}'")

    def _on_delete_macro(self) -> None:
        name = self.macro_name_edit.text().strip()
        rm = self._get_remap_settings()
        macros = rm.get("macros", {})
        if isinstance(macros, dict) and name in macros:
            del macros[name]
            self.macro_name_edit.clear()
            self._refresh_macro_ui()
            self._sync_remapper_config()
            self._save_settings()
            self.statusBar().showMessage(f"Deleted macro '{name}'")
        else:
            self.statusBar().showMessage("Type the macro name to delete in the Macro name box")

    def _get_dz_config(self, target: str) -> Dict[str, object]:
        dz_map = self._settings.setdefault("deadzones", deepcopy(DEFAULT_DEADZONES))
        if not isinstance(dz_map, dict):
            dz_map = deepcopy(DEFAULT_DEADZONES)
            self._settings["deadzones"] = dz_map
        cfg = dz_map.get(target)
        if not isinstance(cfg, dict):
            cfg = dict(DEFAULT_DEADZONES[target])
            dz_map[target] = cfg
        return cfg

    def _select_dz_target(self, target: str) -> None:
        self._dz_target = target
        for k, btn in self.dz_target_btns.items():
            btn.setChecked(k == target)
        cfg = self._get_dz_config(target)
        self.dz_mode_combo.blockSignals(True)
        self.dz_mode_combo.setCurrentText(str(cfg.get("mode", "Advanced Deadzone")))
        self.dz_mode_combo.blockSignals(False)
        self.dz_slider.blockSignals(True)
        self.dz_slider.setValue(int(cfg.get("deadzone", 10)))  # type: ignore[arg-type]
        self.dz_slider.blockSignals(False)
        self.sat_slider.blockSignals(True)
        self.sat_slider.setValue(int(cfg.get("saturation", 100)))  # type: ignore[arg-type]
        self.sat_slider.blockSignals(False)
        self._update_dz_labels_and_preview()

    def _on_dz_changed(self) -> None:
        cfg = self._get_dz_config(self._dz_target)
        cfg["mode"] = self.dz_mode_combo.currentText()
        cfg["deadzone"] = self.dz_slider.value()
        cfg["saturation"] = self.sat_slider.value()
        self._save_settings()
        self._update_dz_labels_and_preview()

    def _update_dz_labels_and_preview(self) -> None:
        dz = self.dz_slider.value()
        sat = self.sat_slider.value()
        mode = self.dz_mode_combo.currentText()
        self.dz_val_lbl.setText(f"{dz}%")
        self.sat_val_lbl.setText(f"{sat / 100.0:.2f}")
        is_pass = mode == "Passthrough"
        self.dz_slider.setEnabled(not is_pass)
        self.sat_slider.setEnabled(mode == "Advanced Deadzone")

        s = self._last_raw_input
        cfg = self._get_dz_config(self._dz_target)
        if self._dz_target == "L3":
            _, _, rnx, rny, anx, any_ = _adjust_stick(s.lx, s.ly, cfg)
            self.deadzone_preview.set_preview("L3", mode, dz, sat, (rnx, rny), (anx, any_))
        elif self._dz_target == "R3":
            _, _, rnx, rny, anx, any_ = _adjust_stick(s.rx, s.ry, cfg)
            self.deadzone_preview.set_preview("R3", mode, dz, sat, (rnx, rny), (anx, any_))
        elif self._dz_target == "L2":
            _, rr, ar = _adjust_trigger(s.l2, cfg)
            self.deadzone_preview.set_preview("L2", mode, dz, sat, (rr, 0.0), (ar, 0.0))
        else:
            _, rr, ar = _adjust_trigger(s.r2, cfg)
            self.deadzone_preview.set_preview("R2", mode, dz, sat, (rr, 0.0), (ar, 0.0))

    def _build_motion_tab(self) -> QWidget:
        tab = QWidget()
        layout = QVBoxLayout(tab)
        layout.setSpacing(10)

        tilt_group = QGroupBox("Controller Tilt (Accelerometer)")
        tilt_layout = QHBoxLayout(tilt_group)
        self.tilt_bubble = TiltBubbleWidget()
        tilt_layout.addWidget(self.tilt_bubble)

        self.accel_lbl = QLabel("X:  +0.00 g\nY:  +0.00 g\nZ:  +0.00 g")
        self.accel_lbl.setStyleSheet("font-family: monospace; font-size: 13px; color: #e2e8f0;")
        tilt_layout.addWidget(self.accel_lbl)
        tilt_layout.addStretch()
        layout.addWidget(tilt_group)

        gyro_group = QGroupBox("Gyroscope (deg/s)")
        gyro_form = QFormLayout(gyro_group)
        self.gyro_bars: Dict[str, QProgressBar] = {}
        self.gyro_val_lbls: Dict[str, QLabel] = {}
        for axis, title in (("gx", "Pitch (RX):"), ("gy", "Yaw (RY):"), ("gz", "Roll (RZ):")):
            row = QHBoxLayout()
            bar = QProgressBar()
            bar.setRange(-250, 250)
            bar.setValue(0)
            bar.setTextVisible(False)
            bar.setFixedHeight(14)
            lbl = QLabel("+0.0 °/s")
            lbl.setFixedWidth(78)
            lbl.setStyleSheet("font-family: monospace; font-size: 12px;")
            row.addWidget(bar, stretch=1)
            row.addWidget(lbl)
            gyro_form.addRow(title, row)
            self.gyro_bars[axis] = bar
            self.gyro_val_lbls[axis] = lbl
        layout.addWidget(gyro_group)

        dsu_group = QGroupBox("CemuHook / DSU Motion Server")
        dsu_layout = QVBoxLayout(dsu_group)

        self.dsu_cb = QCheckBox("Enable DSU Motion Server")
        self.dsu_cb.setChecked(bool(self._settings.get("dsu_enabled", True)))
        self.dsu_cb.toggled.connect(self._on_dsu_changed)
        dsu_layout.addWidget(self.dsu_cb)

        addr_row = QHBoxLayout()
        addr_row.addWidget(QLabel("Host:"))
        self.dsu_host_edit = QLineEdit(str(self._settings.get("dsu_host", "127.0.0.1")))
        self.dsu_host_edit.setFixedWidth(120)
        self.dsu_host_edit.setStyleSheet(
            "background-color: #1e293b; border: 1px solid #334155; border-radius: 6px; padding: 3px 8px; color: #e2e8f0;"
        )
        self.dsu_host_edit.editingFinished.connect(self._on_dsu_changed)
        addr_row.addWidget(self.dsu_host_edit)

        addr_row.addWidget(QLabel("Port:"))
        self.dsu_port_spin = QSpinBox()
        self.dsu_port_spin.setRange(1024, 65535)
        self.dsu_port_spin.setValue(int(self._settings.get("dsu_port", 26760)))  # type: ignore[arg-type]
        self.dsu_port_spin.valueChanged.connect(self._on_dsu_changed)
        addr_row.addWidget(self.dsu_port_spin)
        addr_row.addStretch()
        dsu_layout.addLayout(addr_row)

        self.dsu_status_lbl = QLabel("Stopped")
        self.dsu_status_lbl.setStyleSheet("color: #94a3b8; font-size: 12px;")
        dsu_layout.addWidget(self.dsu_status_lbl)

        dsu_hint = QLabel("In your emulator: enable 'CemuHook / DSU Motion', Host 127.0.0.1, Port 26760, Slot 0.")
        dsu_hint.setWordWrap(True)
        dsu_hint.setStyleSheet("color: #94a3b8; font-size: 11px;")
        dsu_layout.addWidget(dsu_hint)

        layout.addWidget(dsu_group)

        note = QLabel("Note: Motion sensors do not reset the 15-minute idle power-off timer.")
        note.setWordWrap(True)
        note.setStyleSheet("color: #94a3b8; font-size: 12px;")
        layout.addWidget(note)
        layout.addStretch()
        return tab

    def _build_audio_tab(self) -> QWidget:
        tab = QWidget()
        layout = QVBoxLayout(tab)
        layout.setSpacing(12)

        audio_group = QGroupBox("Speaker && Microphone")
        form = QFormLayout(audio_group)

        self.speaker_combo = QComboBox()
        self.speaker_combo.addItems(["internal", "headphone", "both"])
        self.speaker_combo.currentTextChanged.connect(self._on_speaker_changed)
        form.addRow("Speaker Output:", self.speaker_combo)

        self.speaker_vol_slider = QSlider(Qt.Orientation.Horizontal)
        self.speaker_vol_slider.setRange(0, 255)
        self.speaker_vol_slider.setValue(180)
        self.speaker_vol_slider.sliderReleased.connect(self._on_speaker_vol_changed)
        form.addRow("Speaker Volume:", self.speaker_vol_slider)

        self.mic_mute_cb = QCheckBox("Enable controller microphone")
        self.mic_mute_cb.setChecked(True)
        self.mic_mute_cb.toggled.connect(self._on_mic_toggled)
        form.addRow("Microphone:", self.mic_mute_cb)

        self.mic_vol_slider = QSlider(Qt.Orientation.Horizontal)
        self.mic_vol_slider.setRange(0, 255)
        self.mic_vol_slider.setValue(180)
        self.mic_vol_slider.sliderReleased.connect(self._on_mic_vol_changed)
        form.addRow("Mic Volume:", self.mic_vol_slider)

        layout.addWidget(audio_group)

        atten_group = QGroupBox("Motor Attenuation (0 = Full, 7 = Quietest)")
        atten_form = QFormLayout(atten_group)

        self.rumble_atten_slider = QSlider(Qt.Orientation.Horizontal)
        self.rumble_atten_slider.setRange(0, 7)
        self.rumble_atten_slider.setValue(0)
        atten_form.addRow("Rumble Attenuation:", self.rumble_atten_slider)

        self.trig_atten_slider = QSlider(Qt.Orientation.Horizontal)
        self.trig_atten_slider.setRange(0, 7)
        self.trig_atten_slider.setValue(0)
        atten_form.addRow("Trigger Attenuation:", self.trig_atten_slider)

        apply_atten_btn = QPushButton("Apply Attenuation")
        apply_atten_btn.setObjectName("primaryBtn")
        apply_atten_btn.clicked.connect(self._on_apply_attenuation)
        atten_form.addRow(apply_atten_btn)

        layout.addWidget(atten_group)
        layout.addStretch()
        return tab

    def _build_profiles_tab(self) -> QWidget:
        tab = QWidget()
        layout = QVBoxLayout(tab)
        layout.setSpacing(12)

        prof_group = QGroupBox("Saved Controller Profiles")
        prof_layout = QVBoxLayout(prof_group)

        self.profile_list = QListWidget()
        self.profile_list.setMaximumHeight(180)
        self._refresh_profile_list()
        prof_layout.addWidget(self.profile_list)

        btn_row = QHBoxLayout()
        apply_btn = QPushButton("Apply Profile")
        apply_btn.setObjectName("primaryBtn")
        apply_btn.clicked.connect(self._on_apply_selected_profile)
        btn_row.addWidget(apply_btn)

        save_btn = QPushButton("Save Current As...")
        save_btn.clicked.connect(self._on_save_profile)
        btn_row.addWidget(save_btn)

        del_btn = QPushButton("Delete")
        del_btn.setObjectName("dangerBtn")
        del_btn.clicked.connect(self._on_delete_profile)
        btn_row.addWidget(del_btn)
        prof_layout.addLayout(btn_row)

        layout.addWidget(prof_group)
        layout.addStretch()
        return tab

    def _build_power_tab(self) -> QWidget:
        tab = QWidget()
        layout = QVBoxLayout(tab)
        layout.setSpacing(12)

        auto_group = QGroupBox("Idle Auto Power-Off (Bluetooth)")
        auto_layout = QVBoxLayout(auto_group)

        self.auto_off_cb = QCheckBox("Turn off controller automatically when untouched")
        self.auto_off_cb.setChecked(bool(self._settings.get("auto_off_enabled", True)))
        self.auto_off_cb.toggled.connect(self._on_auto_off_changed)
        auto_layout.addWidget(self.auto_off_cb)

        time_row = QHBoxLayout()
        time_row.addWidget(QLabel("Inactivity timeout (minutes):"))
        self.auto_off_spin = QSpinBox()
        self.auto_off_spin.setRange(1, 120)
        self.auto_off_spin.setValue(int(self._settings.get("auto_off_minutes", 15)))  # type: ignore[arg-type]
        self.auto_off_spin.valueChanged.connect(self._on_auto_off_changed)
        time_row.addWidget(self.auto_off_spin)
        time_row.addStretch()
        auto_layout.addLayout(time_row)

        self.idle_countdown_lbl = QLabel("Time until power-off: 15:00")
        self.idle_countdown_lbl.setStyleSheet("font-size: 14px; font-weight: bold; color: #4c8bf5;")
        auto_layout.addWidget(self.idle_countdown_lbl)

        reset_idle_btn = QPushButton("Reset Idle Timer")
        reset_idle_btn.clicked.connect(self._reset_idle_timer)
        auto_layout.addWidget(reset_idle_btn)

        layout.addWidget(auto_group)

        self.batt_group = QGroupBox("Battery Alerts && Lightbar Mode")
        batt_layout = QVBoxLayout(self.batt_group)

        self.low_batt_cb = QCheckBox("Notify when battery is low")
        self.low_batt_cb.setChecked(bool(self._settings.get("low_battery_notify", True)))
        self.low_batt_cb.toggled.connect(self._on_battery_prefs_changed)
        batt_layout.addWidget(self.low_batt_cb)

        thresh_row = QHBoxLayout()
        thresh_row.addWidget(QLabel("Low battery threshold (%):"))
        self.low_batt_spin = QSpinBox()
        self.low_batt_spin.setRange(5, 50)
        self.low_batt_spin.setValue(int(self._settings.get("low_battery_threshold", 20)))  # type: ignore[arg-type]
        self.low_batt_spin.valueChanged.connect(self._on_battery_prefs_changed)
        thresh_row.addWidget(self.low_batt_spin)
        thresh_row.addStretch()
        batt_layout.addLayout(thresh_row)

        self.batt_color_cb = QCheckBox("Battery-color lightbar mode (Green / Amber / Red)")
        self.batt_color_cb.setChecked(bool(self._settings.get("battery_color_mode", False)))
        self.batt_color_cb.toggled.connect(self._on_battery_prefs_changed)
        batt_layout.addWidget(self.batt_color_cb)

        self.mic_batt_cb = QCheckBox("Mic LED battery indicator (flashes low, solid charging)")
        self.mic_batt_cb.setChecked(bool(self._settings.get("mic_battery_mode", False)))
        self.mic_batt_cb.toggled.connect(self._on_battery_prefs_changed)
        batt_layout.addWidget(self.mic_batt_cb)

        layout.addWidget(self.batt_group)

        info_group = QGroupBox("Controller Hardware && Firmware")
        info_layout = QVBoxLayout(info_group)
        self.fw_info_lbl = QLabel("No controller selected.")
        self.fw_info_lbl.setStyleSheet("font-family: monospace; font-size: 12px; color: #9aa5bc;")
        self.fw_info_lbl.setWordWrap(True)
        info_layout.addWidget(self.fw_info_lbl)
        layout.addWidget(info_group)

        layout.addStretch()
        return tab

    def _build_options_tab(self) -> QWidget:
        tab = QWidget()
        layout = QVBoxLayout(tab)
        layout.setSpacing(12)

        startup_group = QGroupBox("Startup")
        startup_layout = QVBoxLayout(startup_group)

        self.autostart_cb = QCheckBox("Start Horizon Controller Manager on login")
        self.autostart_cb.setChecked(AUTOSTART_PATH.exists())
        self.autostart_cb.toggled.connect(self._on_autostart_changed)
        startup_layout.addWidget(self.autostart_cb)

        self.start_minimized_cb = QCheckBox("Start minimized in system tray")
        self.start_minimized_cb.setChecked(bool(self._settings.get("start_minimized", True)))
        self.start_minimized_cb.toggled.connect(self._on_autostart_changed)
        startup_layout.addWidget(self.start_minimized_cb)

        self.auto_update_cb = QCheckBox("Check for GitHub updates on startup")
        self.auto_update_cb.setChecked(bool(self._settings.get("check_updates_on_startup", True)))
        self.auto_update_cb.toggled.connect(self._on_auto_update_pref_changed)
        startup_layout.addWidget(self.auto_update_cb)

        layout.addWidget(startup_group)

        tray_group = QGroupBox("System Tray")
        tray_layout = QVBoxLayout(tray_group)

        self.tray_cb = QCheckBox("Keep running in system tray when window is closed")
        self.tray_cb.setChecked(bool(self._settings.get("minimize_to_tray", True)))
        self.tray_cb.toggled.connect(self._on_tray_pref_changed)
        tray_layout.addWidget(self.tray_cb)

        tray_style_row = QHBoxLayout()
        tray_style_row.addWidget(QLabel("System tray icon:"))
        self.tray_style_combo = QComboBox()
        self.tray_style_combo.addItem("White (dark panel)", "white")
        self.tray_style_combo.addItem("Black (light panel)", "black")
        self.tray_style_combo.addItem("Color (App Logo)", "logo")
        self.tray_style_combo.addItem("Custom...", "custom")
        saved_tray = str(self._settings.get("tray_icon_style", "white"))
        tray_idx = max(0, self.tray_style_combo.findData(saved_tray))
        self.tray_style_combo.blockSignals(True)
        self.tray_style_combo.setCurrentIndex(tray_idx)
        self.tray_style_combo.blockSignals(False)
        self.tray_style_combo.currentIndexChanged.connect(self._on_tray_style_changed)
        tray_style_row.addWidget(self.tray_style_combo)
        tray_style_row.addStretch()
        tray_layout.addLayout(tray_style_row)

        layout.addWidget(tray_group)

        dsu_opt_group = QGroupBox("Motion Server")
        dsu_opt_layout = QVBoxLayout(dsu_opt_group)
        self.options_dsu_cb = QCheckBox("Enable DSU / CemuHook Motion Server")
        self.options_dsu_cb.setChecked(bool(self._settings.get("dsu_enabled", True)))
        self.options_dsu_cb.toggled.connect(self._on_options_dsu_toggled)
        dsu_opt_layout.addWidget(self.options_dsu_cb)
        layout.addWidget(dsu_opt_group)

        deps_group = QGroupBox("System && Dependencies")
        deps_layout = QVBoxLayout(deps_group)

        top_deps = QHBoxLayout()
        self.distro_lbl = QLabel("Distro: Detecting...")
        self.distro_lbl.setStyleSheet("font-weight: bold; color: #38bdf8;")
        top_deps.addWidget(self.distro_lbl)
        top_deps.addStretch()
        recheck_btn = QPushButton("Re-check")
        recheck_btn.clicked.connect(self._refresh_system_deps)
        top_deps.addWidget(recheck_btn)
        deps_layout.addLayout(top_deps)

        self.deps_status_lbl = QLabel("")
        self.deps_status_lbl.setStyleSheet("font-family: monospace; font-size: 12px;")
        self.deps_status_lbl.setWordWrap(True)
        deps_layout.addWidget(self.deps_status_lbl)

        self.deps_fix_box = QPlainTextEdit()
        self.deps_fix_box.setReadOnly(True)
        self.deps_fix_box.setMaximumHeight(64)
        self.deps_fix_box.setStyleSheet(
            "background-color: #0b1220; border: 1px solid #334155; border-radius: 6px; font-family: monospace; font-size: 12px; color: #f0c674;"
        )
        deps_layout.addWidget(self.deps_fix_box)

        self.copy_fix_btn = QPushButton("Copy Fix Command")
        self.copy_fix_btn.clicked.connect(self._copy_fix_command)
        deps_layout.addWidget(self.copy_fix_btn)

        layout.addWidget(deps_group)
        self._refresh_system_deps()
        layout.addStretch()
        return tab

    def _build_about_tab(self) -> QWidget:
        tab = QWidget()
        layout = QVBoxLayout(tab)
        layout.setSpacing(14)
        layout.setContentsMargins(20, 24, 20, 20)

        if LOGO_PATH.exists():
            logo_lbl = QLabel()
            logo_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
            logo_lbl.setPixmap(QIcon(str(LOGO_PATH)).pixmap(96, 96))
            layout.addWidget(logo_lbl)

        title_lbl = QLabel("Horizon Controller Manager")
        title_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        title_lbl.setStyleSheet("font-size: 20px; font-weight: bold; color: #f8fafc;")
        layout.addWidget(title_lbl)

        ver_lbl = QLabel(f"Version {__version__}")
        ver_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        ver_lbl.setStyleSheet("font-size: 13px; font-weight: 600; color: #5eead4;")
        layout.addWidget(ver_lbl)

        desc_lbl = QLabel(
            "Native Linux controller manager and live input tester for DualSense, DualShock 4/3, "
            "Xbox, Switch Pro, 8BitDo, and Razer controllers.\n\n"
            "• Model-aware live tester with stick drift, circularity trace, polling rate (Hz) & rumble\n"
            "• Deadzone & saturation tuning with system-wide uinput virtual controller & A/B↔X/Y swap\n"
            "• DualSense & DS4 Lightbar RGB, Aurora cycle, adaptive triggers, audio/mic & profiles\n"
            "• Built-in CemuHook / DSU UDP motion server for emulators\n"
            "• P1/P2 player slot tracking, Bluetooth reordering, idle auto power-off & tray quick-status"
        )
        desc_lbl.setWordWrap(True)
        desc_lbl.setStyleSheet(
            "background-color: #0b1220; border: 1px solid #24324d; border-radius: 10px; "
            "padding: 14px; color: #cbd5e1; line-height: 1.45;"
        )
        layout.addWidget(desc_lbl)

        tech_lbl = QLabel("Powered by Python, PyQt6, evdev, uinput, dualsensectl & Linux HID drivers")
        tech_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        tech_lbl.setStyleSheet("font-size: 12px; color: #64748b;")
        layout.addWidget(tech_lbl)

        upd_row = QHBoxLayout()
        upd_row.addStretch()
        self.check_updates_btn = QPushButton("Check for Updates")
        self.check_updates_btn.setObjectName("primaryBtn")
        self.check_updates_btn.clicked.connect(lambda: self._check_for_updates(silent=False))
        upd_row.addWidget(self.check_updates_btn)
        upd_row.addStretch()
        layout.addLayout(upd_row)

        self.update_status_lbl = QLabel("")
        self.update_status_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.update_status_lbl.setOpenExternalLinks(True)
        self.update_status_lbl.setStyleSheet("font-size: 12px; color: #94a3b8;")
        layout.addWidget(self.update_status_lbl)

        layout.addStretch()
        return tab

    def _on_auto_update_pref_changed(self) -> None:
        self._settings["check_updates_on_startup"] = self.auto_update_cb.isChecked()
        self._save_settings()

    def _check_for_updates(self, silent: bool = False) -> None:
        if self._update_worker is not None and self._update_worker.isRunning():
            return
        if not silent:
            self.check_updates_btn.setEnabled(False)
            self.update_status_lbl.setText("Checking GitHub releases...")
        self._update_worker = UpdateCheckWorker(__version__, self)
        self._update_worker.finished_check.connect(lambda has_upd, tag, detail: self._on_update_checked(has_upd, tag, detail, silent))
        self._update_worker.start()

    def _on_update_checked(self, has_update: bool, tag: str, detail: str, silent: bool) -> None:
        self.check_updates_btn.setEnabled(True)
        if has_update:
            self.update_status_lbl.setText(
                f"Update available: <b>{tag}</b> — <a style='color:#38bdf8;' href='{detail}'>Open Release</a>"
            )
            self.statusBar().showMessage(f"Update available: {tag}")
            if silent and self._tray:
                self._tray.showMessage(
                    "Horizon Controller Manager Update",
                    f"Version {tag} is available on GitHub.",
                    QSystemTrayIcon.MessageIcon.Information,
                    4000,
                )
        elif not silent:
            if detail.startswith("http"):
                self.update_status_lbl.setText(f"You are up to date (v{__version__}, latest: {tag}).")
            else:
                self.update_status_lbl.setText(f"Update check failed: {detail}")

    def _refresh_system_deps(self) -> None:
        serial = self._active_device.serial if self._active_device else None
        info = check_system_dependencies(serial)
        self.distro_lbl.setText(f"Distro: {info['distro']}")

        lines: List[str] = []
        for name, ok, detail in info["checks"]:  # type: ignore[misc]
            icon = "✓" if ok else "✗"
            lines.append(f"{icon} {name}: {detail}")
        self.deps_status_lbl.setText("\n".join(lines))

        fix_cmd = str(info.get("fix_command", "")).strip()
        has_fix = bool(fix_cmd)
        self.deps_fix_box.setVisible(has_fix)
        self.copy_fix_btn.setVisible(has_fix)
        if has_fix:
            self.deps_fix_box.setPlainText(fix_cmd)

    def _copy_fix_command(self) -> None:
        cb = QApplication.clipboard()
        if cb is not None:
            cb.setText(self.deps_fix_box.toPlainText())
            self.statusBar().showMessage("Copied fix command to clipboard")

    def tray_available(self) -> bool:
        return self._tray is not None

    def _on_autostart_changed(self) -> None:
        enabled = self.autostart_cb.isChecked()
        minimized = self.start_minimized_cb.isChecked()
        self._settings["start_minimized"] = minimized
        self._save_settings()

        if enabled:
            try:
                AUTOSTART_PATH.parent.mkdir(parents=True, exist_ok=True)
                icon_target = LOGO_PATH
                if str(LOGO_PATH).startswith("/tmp/") and LOGO_PATH.exists():
                    persistent_icon = Path.home() / ".local" / "share" / "icons" / "horizon-controller-manager.svg"
                    persistent_icon.parent.mkdir(parents=True, exist_ok=True)
                    persistent_icon.write_text(LOGO_PATH.read_text())
                    icon_target = persistent_icon
                exec_cmd = f"{RUN_SCRIPT_PATH} --minimized" if minimized else str(RUN_SCRIPT_PATH)
                AUTOSTART_PATH.write_text(
                    "[Desktop Entry]\n"
                    "Type=Application\n"
                    "Name=Horizon Controller Manager\n"
                    "Comment=Configure and test PS5 DualSense controller on Linux\n"
                    f"Exec={exec_cmd}\n"
                    f"Icon={icon_target}\n"
                    "Terminal=false\n"
                    "X-GNOME-Autostart-enabled=true\n"
                )
                self.statusBar().showMessage("Enabled start on login")
            except Exception as exc:
                self.statusBar().showMessage(f"Failed to enable autostart: {exc}")
        else:
            try:
                if AUTOSTART_PATH.exists():
                    AUTOSTART_PATH.unlink()
                self.statusBar().showMessage("Disabled start on login")
            except Exception as exc:
                self.statusBar().showMessage(f"Failed to remove autostart: {exc}")

    def _resolve_icon_path(self, style: str, custom_path: str) -> Path:
        if style == "custom" and custom_path and Path(custom_path).exists():
            return Path(custom_path)
        if style == "black":
            return TRAY_BLACK_PATH
        if style == "white":
            return TRAY_WHITE_PATH
        return LOGO_PATH

    def _get_tray_icon(self) -> QIcon:
        style = str(self._settings.get("tray_icon_style", "white"))
        custom = str(self._settings.get("tray_custom_icon", ""))
        icon_path = self._resolve_icon_path(style, custom)
        if icon_path.exists():
            return QIcon(str(icon_path))
        pix = QPixmap(32, 32)
        pix.fill(QColor(255, 255, 255) if style == "white" else QColor(17, 17, 17))
        return QIcon(pix)

    def _apply_window_icon(self) -> None:
        if LOGO_PATH.exists():
            icon = QIcon(str(LOGO_PATH))
            self.setWindowIcon(icon)
            app = QApplication.instance()
            if app is not None:
                app.setWindowIcon(icon)

    def _on_tray_style_changed(self) -> None:
        style = str(self.tray_style_combo.currentData())
        if style == "custom":
            chosen, _ = QFileDialog.getOpenFileName(
                self, "Choose System Tray Icon", str(Path.home()), "Icons (*.svg *.png *.ico)"
            )
            if not chosen:
                prev = str(self._settings.get("tray_icon_style", "white"))
                self.tray_style_combo.blockSignals(True)
                self.tray_style_combo.setCurrentIndex(max(0, self.tray_style_combo.findData(prev)))
                self.tray_style_combo.blockSignals(False)
                return
            self._settings["tray_custom_icon"] = chosen
        self._settings["tray_icon_style"] = style
        self._save_settings()
        if self._tray is not None:
            self._tray.setIcon(self._get_tray_icon())

    def _setup_tray(self) -> None:
        if not QSystemTrayIcon.isSystemTrayAvailable():
            return
        self._tray = QSystemTrayIcon(self._get_tray_icon(), self)
        menu = QMenu()

        self._tray_battery_act = QAction("Battery: --%", self)
        self._tray_battery_act.setEnabled(False)
        menu.addAction(self._tray_battery_act)
        self._tray_devices_menu = menu.addMenu("Connected Controllers")
        menu.addSeparator()

        colors_menu = menu.addMenu("Color Presets")
        aurora_act = QAction("Horizon Logo Scheme", self)
        aurora_act.triggered.connect(lambda: self.horizon_aurora_btn.setChecked(True))
        colors_menu.addAction(aurora_act)
        colors_menu.addSeparator()
        for name, rgb in COLOR_PRESETS:
            act = QAction(name, self)
            act.triggered.connect(lambda _c=False, r=rgb: self._on_preset_color(r))
            colors_menu.addAction(act)

        self._tray_profiles_menu = menu.addMenu("Profiles")
        self._rebuild_tray_profiles_menu()

        power_act = QAction("Power Off Controller", self)
        power_act.triggered.connect(self._tray_power_off)
        menu.addAction(power_act)
        menu.addSeparator()

        show_act = QAction("Show Horizon Controller Manager", self)
        show_act.triggered.connect(self._show_from_tray)
        menu.addAction(show_act)

        quit_act = QAction("Quit", self)
        quit_act.triggered.connect(self._quit_app)
        menu.addAction(quit_act)

        self._tray.setContextMenu(menu)
        self._tray.activated.connect(self._on_tray_activated)
        self._tray.setToolTip("Horizon Controller Manager")
        self._tray.show()

    def _setup_timers(self) -> None:
        # Battery & auto-connect poll every 3s
        self._battery_timer = QTimer(self)
        self._battery_timer.timeout.connect(self._poll_battery)
        self._battery_timer.start(3_000)

        # Idle countdown check every 1s
        self._idle_timer = QTimer(self)
        self._idle_timer.timeout.connect(self._check_idle_timeout)
        self._idle_timer.start(1_000)

        # Horizon logo animated LED cycle timer
        self._aurora_timer = QTimer(self)
        self._aurora_timer.timeout.connect(self._step_horizon_aurora)
        if bool(self._settings.get("horizon_aurora_mode", False)):
            self._start_aurora_timer()

    def _rebuild_controller_cards(self) -> None:
        while self.cards_layout.count():
            item = self.cards_layout.takeAt(0)
            w = item.widget()
            if w is not None:
                w.deleteLater()
        self._cards.clear()

        if not self._devices:
            empty_card = ControllerCard(None, "", False)
            self.cards_layout.addWidget(empty_card)
            self.cards_layout.addStretch()
            return

        active_serial = self._active_device.serial if self._active_device else self._devices[0].serial
        for dev in self._devices:
            prof_txt = self._card_subtitle(dev)
            card = ControllerCard(dev, prof_txt, dev.serial == active_serial)
            card.clicked.connect(self._on_card_clicked)
            card.power_off_requested.connect(self._on_power_off_serial)
            card.make_player1_requested.connect(self._on_make_player1)
            self._cards[dev.serial] = card
            self.cards_layout.addWidget(card)
        self.cards_layout.addStretch()
        self._update_tray_quick_status()

    def _update_tray_quick_status(self) -> None:
        if self._tray is None:
            return
        if not self._devices:
            self._tray.setToolTip("Horizon Controller Manager — No controllers connected")
        else:
            tip_parts = []
            for d in self._devices:
                p_lbl = f"P{d.player_num} " if d.player_num else ""
                b_lbl = f"{d.battery_level}%" if d.battery_level is not None else "--%"
                if d.battery_status in ("charging", "full"):
                    b_lbl = f"⚡{b_lbl}"
                tip_parts.append(f"{p_lbl}{d.name}: {b_lbl}")
            self._tray.setToolTip("Horizon Controller Manager\n" + "\n".join(tip_parts))

        if self._tray_devices_menu is not None:
            self._tray_devices_menu.clear()
            if not self._devices:
                empty_act = QAction("No controllers connected", self)
                empty_act.setEnabled(False)
                self._tray_devices_menu.addAction(empty_act)
            else:
                for d in self._devices:
                    p_lbl = f"P{d.player_num} " if d.player_num else ""
                    b_lbl = f"{d.battery_level}%" if d.battery_level is not None else "--%"
                    if d.battery_status in ("charging", "full"):
                        b_lbl = f"⚡ {b_lbl}"
                    act = QAction(f"{p_lbl}{d.name} ({d.connection}) — {b_lbl}", self)
                    act.setCheckable(True)
                    act.setChecked(self._active_device is not None and self._active_device.serial == d.serial)
                    act.triggered.connect(lambda _c=False, s=d.serial: self._on_card_clicked(s))
                    self._tray_devices_menu.addAction(act)

    @staticmethod
    def _card_subtitle_for_xbox(dev: ControllerDevice) -> str:
        return {
            "xbox_series": "Xbox Series X|S",
            "xbox_elite": "Xbox Elite",
            "xbox_one": "Xbox One",
            "xbox_360": "Xbox 360",
        }.get(dev.model, "Xbox Controller")

    def _card_subtitle(self, dev: ControllerDevice) -> str:
        if dev.kind == "xbox":
            return self._card_subtitle_for_xbox(dev)
        if dev.kind == "ps4":
            return {"ps4_v2": "DualShock 4 v2", "ps4_v1": "DualShock 4 v1"}.get(dev.model, "DualShock 4")
        if dev.kind == "ps3":
            return "DualShock 3"
        if dev.kind == "8bitdo":
            return "8BitDo SN30 / Pro" if dev.model == "8bitdo_sn30" else "8BitDo Ultimate"
        if dev.kind == "razer":
            return "Razer Raiju" if dev.model == "razer_raiju" else "Razer Wolverine"
        if dev.kind == "switch_pro":
            return "Switch Pro"
        return self._active_profile_name

    def _on_card_clicked(self, serial: str) -> None:
        for dev in self._devices:
            if dev.serial == serial:
                self._select_device(dev, apply_saved_color=True)
                self._rebuild_controller_cards()
                return

    def _on_make_player1(self, serial: str) -> None:
        bt_devs = [d for d in self._devices if d.connection.lower() == "bluetooth"]
        if len(bt_devs) < 2:
            self.statusBar().showMessage("Connect at least 2 Bluetooth controllers to reorder player slots")
            return
        ordered = [serial] + [d.serial for d in bt_devs if d.serial != serial]
        self.statusBar().showMessage("Reordering Bluetooth controllers for Player 1...")
        self._bt_reorder_worker = BluetoothReorderWorker(ordered, self)
        self._bt_reorder_worker.finished_reorder.connect(self._on_bt_reorder_finished)
        self._bt_reorder_worker.start()

    def _on_bt_reorder_finished(self, ok: bool, msg: str) -> None:
        self.statusBar().showMessage(msg)
        QTimer.singleShot(800, lambda: self.refresh_devices(apply_saved_color=True))

    def refresh_devices(self, apply_saved_color: bool = True) -> None:
        self._stop_reader()
        self._devices = list_controllers()

        if self._devices:
            self._select_device(self._devices[0], apply_saved_color=apply_saved_color)
        else:
            self._active_device = None
            self._dsu.update_device(None)
            self.controller_widget.set_controller_kind("none")
            self._update_sidebar_for_kind("none")
            self.fw_info_lbl.setText("Connect a controller via Bluetooth or USB and click Refresh.")
            self.statusBar().showMessage("No controller detected")
        self._rebuild_controller_cards()

    def _on_device_selected(self, idx: int) -> None:
        if 0 <= idx < len(self._devices):
            self._select_device(self._devices[idx], apply_saved_color=True)

    def _load_controller_appearance(self, serial: str) -> None:
        per_ctrl = self._settings.get("per_controller")
        if not isinstance(per_ctrl, dict):
            return
        cfg = per_ctrl.get(serial)
        if not isinstance(cfg, dict):
            return
        rgb = cfg.get("rgb")
        if isinstance(rgb, list) and len(rgb) == 3:
            self._current_rgb = [int(rgb[0]), int(rgb[1]), int(rgb[2])]
            self._update_swatch()
            self.controller_widget.set_lightbar_color(*self._current_rgb)
        if "brightness" in cfg:
            b = int(cfg["brightness"])  # type: ignore[arg-type]
            self.brightness_slider.blockSignals(True)
            self.brightness_slider.setValue(b)
            self.brightness_slider.blockSignals(False)
            self.brightness_val_lbl.setText(str(b))
        if "player_leds" in cfg:
            p = max(0, min(7, int(cfg["player_leds"])))  # type: ignore[arg-type]
            self.player_leds_combo.blockSignals(True)
            self.player_leds_combo.setCurrentIndex(p)
            self.player_leds_combo.blockSignals(False)
        if "mic_led" in cfg:
            m = str(cfg["mic_led"])
            self.mic_led_combo.blockSignals(True)
            self.mic_led_combo.setCurrentText(m)
            self.mic_led_combo.blockSignals(False)

    def _save_controller_appearance(self) -> None:
        if self._active_device is None:
            return
        per_ctrl = self._settings.setdefault("per_controller", {})
        if not isinstance(per_ctrl, dict):
            per_ctrl = {}
            self._settings["per_controller"] = per_ctrl
        per_ctrl[self._active_device.serial] = {
            "rgb": list(self._current_rgb),
            "brightness": self.brightness_slider.value(),
            "player_leds": int(self.player_leds_combo.currentData()),
            "mic_led": self.mic_led_combo.currentText(),
        }

    def _apply_saved_appearance(self, serial: str) -> None:
        if self._active_device is None or self._active_device.serial != serial:
            return
        r, g, b = self._current_rgb
        bright = self.brightness_slider.value()
        set_lightbar(serial, r, g, b, bright, kind=self._active_device.kind if self._active_device else "dualsense")
        if self._active_device and self._active_device.kind == "dualsense":
            set_player_leds(serial, int(self.player_leds_combo.currentData()))
            set_mic_led(serial, self.mic_led_combo.currentText())

    def _update_sidebar_for_kind(self, kind: str) -> None:
        hidden_tabs: set[str]
        if kind == "none":
            hidden_tabs = {
                "Colors & LEDs",
                "Triggers",
                "Deadzones",
                "Remapping",
                "Audio & Mic",
                "Motion",
                "Profiles",
                "Power & Auto-Off",
            }
        elif kind in ("xbox", "8bitdo", "razer"):
            hidden_tabs = {"Colors & LEDs", "Triggers", "Audio & Mic", "Motion", "Profiles"}
        elif kind == "ps3":
            hidden_tabs = {"Colors & LEDs", "Triggers", "Audio & Mic", "Profiles"}
        elif kind == "switch_pro":
            hidden_tabs = {"Colors & LEDs", "Triggers", "Audio & Mic", "Profiles"}
        elif kind == "ps4":
            hidden_tabs = {"Triggers", "Audio & Mic", "Profiles"}
        else:
            hidden_tabs = set()

        has_lightbar = kind in ("dualsense", "ps4")
        self.telem_panel.setVisible(kind != "none")
        self.leds_group.setVisible(kind == "dualsense")
        self.batt_group.setTitle("Battery Alerts && Lightbar Mode" if has_lightbar else "Battery Alerts")
        self.batt_color_cb.setVisible(has_lightbar)
        self.mic_batt_cb.setVisible(kind == "dualsense")
        for i in range(self.nav_list.count()):
            item = self.nav_list.item(i)
            if item is not None:
                item.setHidden(item.text() in hidden_tabs)
        cur_item = self.nav_list.currentItem()
        if cur_item is not None and cur_item.isHidden():
            for i in range(self.nav_list.count()):
                it = self.nav_list.item(i)
                if it is not None and not it.isHidden():
                    self.nav_list.setCurrentRow(i)
                    break

    def _select_device(self, dev: ControllerDevice, apply_saved_color: bool) -> None:
        self._stop_reader()
        self._active_device = dev
        self._dsu.update_device(dev)
        self._reset_idle_timer()

        self.controller_widget.set_controller_kind(dev.kind, dev.model)
        self._update_sidebar_for_kind(dev.kind)

        if dev.kind in ("dualsense", "ps4"):
            self._load_controller_appearance(dev.serial)
            self._save_controller_appearance()
            self._save_settings()
            self.fw_info_lbl.setText(read_info(dev.serial) if dev.kind == "dualsense" else read_xbox_info(dev))
            self._update_udev_banner()
            if apply_saved_color:
                self._apply_saved_appearance(dev.serial)
                QTimer.singleShot(800, lambda s=dev.serial: self._apply_saved_appearance(s))
        else:
            self.fw_info_lbl.setText(read_xbox_info(dev))
            self.udev_banner.setVisible(False)

        self._update_battery_ui(dev.battery_level, dev.battery_status)

        if dev.gamepad_path or dev.touchpad_path or dev.motion_path:
            self._reader = EvdevReaderWorker(dev.gamepad_path, dev.touchpad_path, dev.motion_path)
            self._reader.state_updated.connect(self._on_input_state)
            self._reader.motion_updated.connect(self._on_motion_state)
            self._reader.polling_updated.connect(self._on_polling_updated)
            self._reader.activity_detected.connect(self._reset_idle_timer)
            self._reader.device_disconnected.connect(self._on_evdev_disconnected)
            self._reader.start()
            self.statusBar().showMessage(f"Connected to {dev.serial} ({dev.connection})")
        else:
            self.statusBar().showMessage(f"Connected to {dev.serial} (evdev input device not found)")

    def _stop_reader(self) -> None:
        if self._reader is not None:
            self._reader.stop()
            self._reader.wait(500)
            self._reader = None

    def _on_evdev_disconnected(self, _reason: str) -> None:
        self.statusBar().showMessage("Controller disconnected")
        QTimer.singleShot(500, lambda: self.refresh_devices(apply_saved_color=False))

    def _on_polling_updated(self, hz: float, ms: float) -> None:
        if hz <= 0.0:
            self.poll_label.setText("  |  Poll: -- Hz")
        else:
            self.poll_label.setText(f"  |  Poll: {hz:.0f} Hz ({ms:.1f} ms)")

    def _on_input_state(self, state: InputState) -> None:
        self._last_raw_input = state
        # Apply deadzone & saturation adjustments for DSU output
        adj_state = deepcopy(state)
        adj_state.lx, adj_state.ly, *_ = _adjust_stick(state.lx, state.ly, self._get_dz_config("L3"))
        adj_state.rx, adj_state.ry, *_ = _adjust_stick(state.rx, state.ry, self._get_dz_config("R3"))
        adj_state.l2, *_ = _adjust_trigger(state.l2, self._get_dz_config("L2"))
        adj_state.r2, *_ = _adjust_trigger(state.r2, self._get_dz_config("R2"))
        self._dsu.update_input(adj_state)
        if self._remapper.is_running:
            self._remapper.update(state, self._settings.get("deadzones", {}))  # type: ignore[arg-type]
        self._update_dz_labels_and_preview()

        self.controller_widget.set_input_state(state)
        t0 = state.touches.get(0, (False, 0, 0))
        touch_str = f"({t0[1]}, {t0[2]})" if t0[0] else "--"
        self.telem_label.setText(
            f"LS: ({state.lx}, {state.ly})  RS: ({state.rx}, {state.ry})  L2: {state.l2}  R2: {state.r2}"
        )
        self.touch_label.setText(f"Touch: {touch_str}")
        ldrift = math.hypot((state.lx - 127.5) / 127.5, (state.ly - 127.5) / 127.5) * 100.0
        rdrift = math.hypot((state.rx - 127.5) / 127.5, (state.ry - 127.5) / 127.5) * 100.0
        self.drift_label.setText(f"LS Drift: {ldrift:.1f}% | RS Drift: {rdrift:.1f}%")

    def _on_uinput_toggled(self, checked: bool) -> None:
        for cb in (self.uinput_cb, getattr(self, "remap_uinput_cb", None)):
            if cb is not None and cb.isChecked() != checked:
                cb.blockSignals(True)
                cb.setChecked(checked)
                cb.blockSignals(False)
        if checked:
            ok, msg = self._remapper.start()
            if ok:
                self.uinput_status_lbl.setText("Active — Horizon Virtual Controller is publishing processed inputs")
                self.uinput_status_lbl.setStyleSheet("color: #4ade80; font-size: 11px;")
            else:
                for cb in (self.uinput_cb, getattr(self, "remap_uinput_cb", None)):
                    if cb is not None:
                        cb.blockSignals(True)
                        cb.setChecked(False)
                        cb.blockSignals(False)
                self.uinput_status_lbl.setText(f"Could not start uinput: {msg}")
                self.uinput_status_lbl.setStyleSheet("color: #f87171; font-size: 11px;")
        else:
            self._remapper.stop()
            self.uinput_status_lbl.setText("Off — creates a virtual Xbox 360 gamepad when enabled")
            self.uinput_status_lbl.setStyleSheet("color: #94a3b8; font-size: 11px;")

    def _on_swap_ab_xy_toggled(self, checked: bool) -> None:
        self._settings["swap_ab_xy"] = checked
        self._remapper.set_swap_ab_xy(checked)
        self._save_settings()

    def _on_motion_state(self, motion: MotionState) -> None:
        self._dsu.update_motion(motion)
        self.tilt_bubble.set_accel(motion.ax, motion.ay, motion.az)
        ax_g = motion.ax / 8192.0
        ay_g = motion.ay / 8192.0
        az_g = motion.az / 8192.0
        self.accel_lbl.setText(f"X: {ax_g:+.2f} g\nY: {ay_g:+.2f} g\nZ: {az_g:+.2f} g")

        for axis, raw in (("gx", motion.gx), ("gy", motion.gy), ("gz", motion.gz)):
            dps = raw / 1024.0
            self.gyro_bars[axis].setValue(max(-250, min(250, int(dps))))
            self.gyro_val_lbls[axis].setText(f"{dps:+.1f} °/s")

    def _poll_battery(self) -> None:
        current_devs = list_controllers()
        current_serials = {d.serial for d in current_devs}
        known_serials = {d.serial for d in self._devices}

        if self._active_device is None:
            if current_devs:
                self.refresh_devices(apply_saved_color=True)
            return

        if current_serials != known_serials:
            active_serial = self._active_device.serial
            if active_serial not in current_serials:
                self.refresh_devices(apply_saved_color=True)
                return
            self._devices = current_devs
            for d in self._devices:
                if d.serial == active_serial:
                    self._active_device = d
                    break
            self._rebuild_controller_cards()
            self.statusBar().showMessage(f"{len(self._devices)} controllers connected")
            return

        level, status = read_battery(self._active_device.serial, self._active_device.kind)
        self._update_battery_ui(level, status)

    def _update_battery_ui(self, level: Optional[int], status: str) -> None:
        if level is None:
            return
        if self._active_device is not None:
            self._active_device.battery_level = level
            self._active_device.battery_status = status
            if self._active_device.serial in self._cards:
                prof_txt = self._card_subtitle(self._active_device)
                self._cards[self._active_device.serial].update_status(
                    level, status, self._active_device.connection, prof_txt
                )
        if self._tray_battery_act is not None:
            self._tray_battery_act.setText(f"Battery: {level}% ({status.capitalize()})")
        self._update_tray_quick_status()

        # Low-battery notification
        thresh = self.low_batt_spin.value()
        if self.low_batt_cb.isChecked() and status not in ("charging", "full") and level <= thresh:
            if not self._low_battery_notified:
                self._low_battery_notified = True
                if self._tray:
                    self._tray.showMessage(
                        "DualSense Low Battery",
                        f"Controller battery is at {level}%.",
                        QSystemTrayIcon.MessageIcon.Warning,
                        4000,
                    )
        elif level > thresh or status in ("charging", "full"):
            self._low_battery_notified = False

        # Battery-color lightbar mode (DualSense & DualShock 4)
        if self.batt_color_cb.isChecked() and self._active_device is not None and self._active_device.kind in ("dualsense", "ps4"):
            if level <= thresh:
                rgb = (235, 45, 70)
            elif level <= 50:
                rgb = (255, 185, 25)
            else:
                rgb = (30, 205, 115)
            if list(rgb) != self._current_rgb:
                self._apply_lightbar(*rgb)

        # Mic LED battery indicator mode (DualSense only)
        if self.mic_batt_cb.isChecked() and self._active_device is not None and self._active_device.kind == "dualsense":
            if status not in ("charging", "full") and level <= thresh:
                mic_target = "pulse"
            elif status in ("charging", "full"):
                mic_target = "on"
            else:
                mic_target = "off"
            if mic_target != self._last_mic_battery_state:
                self._last_mic_battery_state = mic_target
                set_mic_led(self._active_device.serial, mic_target)

    def _reset_idle_timer(self) -> None:
        self._last_activity_ts = time.monotonic()
        self._auto_off_triggered = False

    def _check_idle_timeout(self) -> None:
        self._update_dsu_status()
        if not self.auto_off_cb.isChecked() or self._active_device is None:
            self.idle_countdown_lbl.setText("Auto power-off: Disabled" if not self.auto_off_cb.isChecked() else "No controller connected")
            return

        if self._active_device.connection.lower() != "bluetooth":
            self.idle_countdown_lbl.setText("USB connected (auto power-off applies to Bluetooth)")
            return

        timeout_sec = self.auto_off_spin.value() * 60
        elapsed = time.monotonic() - self._last_activity_ts
        remaining = max(0, int(timeout_sec - elapsed))
        mins, secs = divmod(remaining, 60)
        self.idle_countdown_lbl.setText(f"Time until power-off: {mins:02d}:{secs:02d}")

        if remaining == 0 and not self._auto_off_triggered:
            self._auto_off_triggered = True
            serial = self._active_device.serial
            ok, msg = power_off_controller(serial, self._active_device.kind)
            if ok:
                self.statusBar().showMessage(f"Controller {serial} powered off after inactivity")
                if self._tray:
                    self._tray.showMessage("Horizon Controller Manager", f"Turned off {serial} after {self.auto_off_spin.value()} min of inactivity.")
                QTimer.singleShot(800, lambda: self.refresh_devices(apply_saved_color=False))
            else:
                self.statusBar().showMessage(f"Auto power-off failed: {msg}")

    def _update_swatch(self) -> None:
        r, g, b = self._current_rgb
        self.color_swatch.setStyleSheet(
            f"background-color: rgb({r}, {g}, {b}); border: 1px solid #4c566a; border-radius: 6px;"
        )

    def _on_pick_color(self) -> None:
        initial = QColor(*self._current_rgb)
        color = QColorDialog.getColor(initial, self, "Select DualSense Lightbar Color")
        if color.isValid():
            self._stop_aurora_mode()
            self._apply_lightbar(color.red(), color.green(), color.blue())

    def _on_preset_color(self, rgb: tuple[int, int, int]) -> None:
        self._stop_aurora_mode()
        self._apply_lightbar(rgb[0], rgb[1], rgb[2], disable=(rgb == (0, 0, 0)))

    def _stop_aurora_mode(self) -> None:
        if self.horizon_aurora_btn.isChecked():
            self.horizon_aurora_btn.blockSignals(True)
            self.horizon_aurora_btn.setChecked(False)
            self.horizon_aurora_btn.blockSignals(False)
        self._aurora_timer.stop()
        self._settings["horizon_aurora_mode"] = False

    def _start_aurora_timer(self) -> None:
        serial = self._active_device.serial if self._active_device else None
        sysfs_ok, _ = check_led_permissions(serial)
        self._aurora_timer.start(200 if sysfs_ok else 1200)

    def _on_horizon_aurora_toggled(self, enabled: bool) -> None:
        self._settings["horizon_aurora_mode"] = enabled
        self._save_settings()
        if enabled:
            self._start_aurora_timer()
            self._step_horizon_aurora()
            self.statusBar().showMessage("Horizon Logo LED cycle enabled")
        else:
            self._aurora_timer.stop()
            self.statusBar().showMessage("Horizon Logo LED cycle stopped")

    def _step_horizon_aurora(self) -> None:
        if not self.horizon_aurora_btn.isChecked():
            self._aurora_timer.stop()
            return
        stops = [(45, 212, 191), (56, 189, 248), (168, 85, 247), (45, 212, 191)]
        self._aurora_phase = (self._aurora_phase + 0.03) % 1.0
        scaled = self._aurora_phase * 3.0
        idx = int(scaled) % 3
        frac = scaled - int(scaled)
        c1, c2 = stops[idx], stops[idx + 1]
        r = int(c1[0] + (c2[0] - c1[0]) * frac)
        g = int(c1[1] + (c2[1] - c1[1]) * frac)
        b = int(c1[2] + (c2[2] - c1[2]) * frac)
        self._apply_lightbar(r, g, b)

    def _on_brightness_changed(self, value: int) -> None:
        self.brightness_val_lbl.setText(str(value))
        self._settings["brightness"] = value
        self._save_controller_appearance()
        self._save_settings()
        r, g, b = self._current_rgb
        if self._active_device:
            set_lightbar(self._active_device.serial, r, g, b, value, kind=self._active_device.kind)

    def _apply_lightbar(self, r: int, g: int, b: int, disable: bool = False) -> None:
        self._current_rgb = [r, g, b]
        self._settings["rgb"] = self._current_rgb
        self._save_controller_appearance()
        self._save_settings()
        self._update_swatch()
        self.controller_widget.set_lightbar_color(r, g, b)

        if self._active_device:
            if disable:
                ok, msg = set_lightbar(self._active_device.serial, 0, 0, 0, 0, kind=self._active_device.kind)
            else:
                ok, msg = set_lightbar(
                    self._active_device.serial, r, g, b, self.brightness_slider.value(), kind=self._active_device.kind
                )
            self.statusBar().showMessage("Lightbar updated" if ok else f"Lightbar error: {msg}")

    def _on_player_leds_changed(self, _idx: int) -> None:
        num = int(self.player_leds_combo.currentData())
        self._settings["player_leds"] = num
        self._save_controller_appearance()
        self._save_settings()
        if self._active_device:
            ok, msg = set_player_leds(self._active_device.serial, num)
            self.statusBar().showMessage(f"Player LEDs set to {num}" if ok else f"Error: {msg}")

    def _on_mic_led_changed(self, state: str) -> None:
        self._settings["mic_led"] = state
        self._save_controller_appearance()
        self._save_settings()
        if self._active_device:
            ok, msg = set_mic_led(self._active_device.serial, state)
            self.statusBar().showMessage(f"Mic LED set to {state}" if ok else f"Error: {msg}")

    def _on_apply_trigger(self) -> None:
        if not self._active_device:
            return
        side = self.trig_side_combo.currentText()
        mode = self.trig_mode_combo.currentText()
        pos = self.trig_pos_slider.value()
        strength = self.trig_strength_slider.value()

        if mode == "off":
            params: List[int] = []
        elif mode == "feedback":
            params = [pos, strength]
        elif mode == "weapon":
            start = min(pos, 7)
            stop = min(9, start + 3)
            params = [start, stop, strength]
        elif mode == "bow":
            start = min(pos, 7)
            stop = min(9, start + 3)
            params = [start, stop, strength, strength]
        else:  # vibration
            params = [pos, strength, 20]

        ok, msg = set_trigger_effect(self._active_device.serial, side, mode, params)
        self.statusBar().showMessage(f"Trigger ({side}) set to {mode}" if ok else f"Trigger error: {msg}")

    def _on_reset_trigger(self) -> None:
        if not self._active_device:
            return
        ok, msg = set_trigger_effect(self._active_device.serial, "both", "off", [])
        self.statusBar().showMessage("Adaptive triggers reset" if ok else f"Trigger error: {msg}")

    def _on_test_rumble(self, left: bool = True, right: bool = True, label: str = "Both") -> None:
        if not self._active_device or not self._active_device.gamepad_path:
            self.statusBar().showMessage("No gamepad device available for rumble")
            return
        pct = self.rumble_intensity_slider.value()
        dur_ms = int(self.rumble_duration_combo.currentData())
        mag = max(0x1000, min(0xFFFF, int(round(0xFFFF * (pct / 100.0)))))
        strong = mag if left else 0
        weak = mag if right else 0
        path = self._active_device.gamepad_path
        is_xbox_bt = self._active_device.kind == "xbox" and self._active_device.connection.lower() == "bluetooth"

        class _RumbleThread(QThread):
            done = pyqtSignal(bool)

            def run(self_t) -> None:
                self_t.done.emit(trigger_rumble(path, strong=strong, weak=weak, duration_ms=dur_ms))

        self.statusBar().showMessage(f"Playing {label} rumble ({pct}%, {dur_ms} ms)...")
        self._rumble_worker = _RumbleThread(self)
        self._rumble_worker.done.connect(
            lambda ok: self.statusBar().showMessage(
                f"Rumble test ({label}, {pct}%, {dur_ms} ms) played"
                if ok
                else (
                    "Rumble not supported over Bluetooth on stock driver (use USB for rumble)"
                    if is_xbox_bt
                    else "Rumble test failed"
                )
            )
        )
        self._rumble_worker.start()

    def _on_options_dsu_toggled(self, checked: bool) -> None:
        if self.dsu_cb.isChecked() != checked:
            self.dsu_cb.setChecked(checked)

    def _on_dsu_changed(self) -> None:
        enabled = self.dsu_cb.isChecked()
        if hasattr(self, "options_dsu_cb") and self.options_dsu_cb.isChecked() != enabled:
            self.options_dsu_cb.blockSignals(True)
            self.options_dsu_cb.setChecked(enabled)
            self.options_dsu_cb.blockSignals(False)
        self._settings["dsu_enabled"] = enabled
        self._settings["dsu_host"] = self.dsu_host_edit.text().strip() or "127.0.0.1"
        self._settings["dsu_port"] = self.dsu_port_spin.value()
        self._save_settings()
        self._sync_dsu_server()

    def _sync_dsu_server(self) -> None:
        if self.dsu_cb.isChecked():
            host = self.dsu_host_edit.text().strip() or "127.0.0.1"
            port = self.dsu_port_spin.value()
            ok, msg = self._dsu.start(host, port)
            if not ok:
                self.dsu_status_lbl.setStyleSheet("color: #f47067; font-size: 12px;")
                self.dsu_status_lbl.setText(f"Error: {msg}")
                return
        else:
            self._dsu.stop()
        self._update_dsu_status()

    def _update_dsu_status(self) -> None:
        if self._dsu.is_running():
            clients = self._dsu.subscriber_count()
            self.dsu_status_lbl.setStyleSheet("color: #56d364; font-size: 12px; font-weight: 600;")
            self.dsu_status_lbl.setText(
                f"Running on {self._dsu.host}:{self._dsu.port} • {clients} client(s) connected"
            )
        else:
            self.dsu_status_lbl.setStyleSheet("color: #94a3b8; font-size: 12px;")
            self.dsu_status_lbl.setText("Stopped")

    def _on_auto_off_changed(self) -> None:
        self._settings["auto_off_enabled"] = self.auto_off_cb.isChecked()
        self._settings["auto_off_minutes"] = self.auto_off_spin.value()
        self._save_settings()
        self._reset_idle_timer()

    def _on_battery_prefs_changed(self) -> None:
        self._settings["low_battery_notify"] = self.low_batt_cb.isChecked()
        self._settings["low_battery_threshold"] = self.low_batt_spin.value()
        self._settings["battery_color_mode"] = self.batt_color_cb.isChecked()
        self._settings["mic_battery_mode"] = self.mic_batt_cb.isChecked()
        self._save_settings()
        if not self.mic_batt_cb.isChecked() and self._last_mic_battery_state is not None:
            self._last_mic_battery_state = None
            if self._active_device is not None:
                set_mic_led(self._active_device.serial, self.mic_led_combo.currentText())
        self._poll_battery()

    def _on_speaker_changed(self, state: str) -> None:
        if self._active_device:
            ok, msg = set_speaker_state(self._active_device.serial, state)
            self.statusBar().showMessage(f"Speaker output: {state}" if ok else f"Speaker error: {msg}")

    def _on_speaker_vol_changed(self) -> None:
        if self._active_device:
            vol = self.speaker_vol_slider.value()
            ok, msg = set_volume(self._active_device.serial, vol)
            self.statusBar().showMessage(f"Speaker volume: {vol}" if ok else f"Volume error: {msg}")

    def _on_mic_toggled(self, enabled: bool) -> None:
        if self._active_device:
            ok, msg = set_microphone_state(self._active_device.serial, enabled)
            self.statusBar().showMessage("Microphone enabled" if (ok and enabled) else ("Microphone muted" if ok else f"Mic error: {msg}"))

    def _on_mic_vol_changed(self) -> None:
        if self._active_device:
            vol = self.mic_vol_slider.value()
            ok, msg = set_microphone_volume(self._active_device.serial, vol)
            self.statusBar().showMessage(f"Mic volume: {vol}" if ok else f"Mic volume error: {msg}")

    def _on_apply_attenuation(self) -> None:
        if self._active_device:
            r_att = self.rumble_atten_slider.value()
            t_att = self.trig_atten_slider.value()
            ok, msg = set_attenuation(self._active_device.serial, r_att, t_att)
            self.statusBar().showMessage(f"Attenuation set (Rumble={r_att}, Trigger={t_att})" if ok else f"Error: {msg}")

    def _get_profiles(self) -> Dict[str, Dict[str, object]]:
        profs = self._settings.get("profiles")
        if isinstance(profs, dict) and profs:
            return profs  # type: ignore[return-value]
        return dict(DEFAULT_PROFILES)

    def _refresh_profile_list(self) -> None:
        self.profile_list.clear()
        for name in self._get_profiles():
            self.profile_list.addItem(name)
        if self.profile_list.count() > 0:
            self.profile_list.setCurrentRow(0)

    def _rebuild_tray_profiles_menu(self) -> None:
        if self._tray_profiles_menu is None:
            return
        self._tray_profiles_menu.clear()
        for name in self._get_profiles():
            act = QAction(name, self)
            act.triggered.connect(lambda _c=False, n=name: self._apply_profile(n))
            self._tray_profiles_menu.addAction(act)

    def _apply_profile(self, name: str) -> None:
        prof = self._get_profiles().get(name)
        if not prof:
            return
        rgb = prof.get("rgb", [45, 212, 191])
        bright = int(prof.get("brightness", 255))  # type: ignore[arg-type]
        pled = int(prof.get("player_leds", 1))  # type: ignore[arg-type]
        self.brightness_slider.blockSignals(True)
        self.brightness_slider.setValue(bright)
        self.brightness_slider.blockSignals(False)
        self.brightness_val_lbl.setText(str(bright))

        self.player_leds_combo.setCurrentIndex(max(0, min(7, pled)))
        self._apply_lightbar(int(rgb[0]), int(rgb[1]), int(rgb[2]), disable=(rgb == [0, 0, 0]))  # type: ignore[index]

        self.trig_side_combo.setCurrentText(str(prof.get("trigger_side", "both")))
        self.trig_mode_combo.setCurrentText(str(prof.get("trigger_mode", "off")))
        self.trig_pos_slider.setValue(int(prof.get("trigger_pos", 2)))  # type: ignore[arg-type]
        self.trig_strength_slider.setValue(int(prof.get("trigger_strength", 6)))  # type: ignore[arg-type]
        self._on_apply_trigger()

        self.rumble_atten_slider.setValue(int(prof.get("rumble_atten", 0)))  # type: ignore[arg-type]
        self.trig_atten_slider.setValue(int(prof.get("trigger_atten", 0)))  # type: ignore[arg-type]
        self._on_apply_attenuation()
        self._active_profile_name = name if "Profile" in name else f"{name} Profile"
        if self._active_device is not None and self._active_device.serial in self._cards:
            self._cards[self._active_device.serial].profile_lbl.setText(self._active_profile_name)
        self.statusBar().showMessage(f"Applied profile: {name}")

    def _on_apply_selected_profile(self) -> None:
        item = self.profile_list.currentItem()
        if item is not None:
            self._apply_profile(item.text())

    def _on_save_profile(self) -> None:
        name, ok = QInputDialog.getText(self, "Save Profile", "Profile name:")
        name = name.strip()
        if not ok or not name:
            return
        profs = dict(self._get_profiles())
        profs[name] = {
            "rgb": list(self._current_rgb),
            "brightness": self.brightness_slider.value(),
            "player_leds": int(self.player_leds_combo.currentData()),
            "trigger_side": self.trig_side_combo.currentText(),
            "trigger_mode": self.trig_mode_combo.currentText(),
            "trigger_pos": self.trig_pos_slider.value(),
            "trigger_strength": self.trig_strength_slider.value(),
            "rumble_atten": self.rumble_atten_slider.value(),
            "trigger_atten": self.trig_atten_slider.value(),
        }
        self._settings["profiles"] = profs
        self._save_settings()
        self._refresh_profile_list()
        self._rebuild_tray_profiles_menu()
        self.statusBar().showMessage(f"Saved profile: {name}")

    def _on_delete_profile(self) -> None:
        item = self.profile_list.currentItem()
        if item is None:
            return
        name = item.text()
        profs = dict(self._get_profiles())
        if name in profs and len(profs) > 1:
            del profs[name]
            self._settings["profiles"] = profs
            self._save_settings()
            self._refresh_profile_list()
            self._rebuild_tray_profiles_menu()
            self.statusBar().showMessage(f"Deleted profile: {name}")

    def _tray_power_off(self) -> None:
        if self._active_device:
            ok, msg = power_off_controller(self._active_device.serial, self._active_device.kind)
            self.statusBar().showMessage("Controller powered off" if ok else f"Power off failed: {msg}")
            if ok:
                QTimer.singleShot(800, lambda: self.refresh_devices(apply_saved_color=False))

    def _on_tray_pref_changed(self) -> None:
        self._settings["minimize_to_tray"] = self.tray_cb.isChecked()
        self._save_settings()

    def _on_power_off_serial(self, serial: str) -> None:
        if not serial:
            return
        kind = next((d.kind for d in self._devices if d.serial == serial), "dualsense")
        label = {
            "xbox": "Xbox",
            "ps4": "DualShock 4",
            "ps3": "DualShock 3",
            "8bitdo": "8BitDo",
            "razer": "Razer",
            "switch_pro": "Switch Pro",
        }.get(kind, "DualSense")
        reply = QMessageBox.question(
            self,
            "Power Off Controller",
            f"Turn off {label} controller {serial} now?",
        )
        if reply == QMessageBox.StandardButton.Yes:
            ok, msg = power_off_controller(serial, kind)
            self.statusBar().showMessage("Controller powered off" if ok else f"Power off failed: {msg}")
            if ok:
                QTimer.singleShot(800, lambda: self.refresh_devices(apply_saved_color=False))

    def _update_udev_banner(self) -> bool:
        serial = self._active_device.serial if self._active_device else None
        ok, msg = check_led_permissions(serial)
        if ok:
            self.udev_banner.setVisible(False)
        else:
            self.udev_banner.setVisible(True)
            self.udev_banner.setStyleSheet(
                "background-color: #2c2416; border: 1px solid #8a6420; border-radius: 8px; padding: 6px;"
            )
            self.udev_status_lbl.setStyleSheet("border: none; color: #f0c674; font-weight: 600;")
            self.udev_status_lbl.setText(f"⚠ {msg}")
            self.install_udev_btn.setVisible(True)
        return ok

    def _check_led_permissions_startup(self) -> None:
        if self._update_udev_banner():
            return
        box = QMessageBox(self)
        box.setWindowTitle("LED Permissions Required")
        box.setIcon(QMessageBox.Icon.Information)
        box.setText("Horizon Controller Manager needs a udev rule to change the PS5 controller's lightbar colors.")
        box.setInformativeText(
            "This installs /etc/udev/rules.d/70-dualsense-leds.rules so your user can control the controller's RGB LEDs."
        )
        install_btn = box.addButton("Install Now", QMessageBox.ButtonRole.AcceptRole)
        box.addButton("Later", QMessageBox.ButtonRole.RejectRole)
        box.exec()
        if box.clickedButton() == install_btn:
            self._on_install_udev_rules()

    def _on_install_udev_rules(self) -> None:
        ok, msg = install_udev_rules_gui()
        if ok:
            self._update_udev_banner()
            if self._active_device:
                r, g, b = self._current_rgb
                set_lightbar(
                    self._active_device.serial, r, g, b, self.brightness_slider.value(), kind=self._active_device.kind
                )
            self.statusBar().showMessage("LED udev rules installed and applied")
        else:
            QMessageBox.warning(
                self,
                "udev Installation Failed",
                f"Could not install udev rules automatically:\n{msg}\n\n"
                "You can run install_udev_rules.sh in a terminal instead.",
            )

    def _show_from_tray(self) -> None:
        self.showNormal()
        self.activateWindow()

    def _on_tray_activated(self, reason: QSystemTrayIcon.ActivationReason) -> None:
        if reason == QSystemTrayIcon.ActivationReason.Trigger:
            if self.isVisible():
                self.hide()
            else:
                self._show_from_tray()

    def _quit_app(self) -> None:
        self._stop_reader()
        self._remapper.stop()
        self._dsu.stop()
        if self._tray:
            self._tray.hide()
        from PyQt6.QtWidgets import QApplication
        QApplication.quit()

    def closeEvent(self, event) -> None:  # type: ignore[override]
        if self._tray and self.tray_cb.isChecked():
            event.ignore()
            self.hide()
            return
        self._stop_reader()
        self._remapper.stop()
        self._dsu.stop()
        super().closeEvent(event)
