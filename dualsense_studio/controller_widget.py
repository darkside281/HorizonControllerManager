"""Custom QPainter widget visualizing live DualSense button, trigger, stick, and touchpad state."""

from __future__ import annotations

from typing import List, Optional, Tuple

from PyQt6.QtCore import QPointF, QRectF, Qt
from PyQt6.QtGui import QBrush, QColor, QFont, QLinearGradient, QPainter, QPainterPath, QPen, QPolygonF
from PyQt6.QtWidgets import QWidget

from .backend import InputState


class DualSenseWidget(QWidget):
    """Interactive visual representation of a PS5 DualSense controller."""

    def __init__(self, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self.setMinimumSize(540, 360)
        self._state = InputState()
        self._lightbar_color = QColor(0, 112, 243)
        self._circularity_enabled = False
        self._left_trail: List[Tuple[float, float]] = []
        self._right_trail: List[Tuple[float, float]] = []

    def set_circularity_mode(self, enabled: bool) -> None:
        self._circularity_enabled = enabled
        if not enabled:
            self._left_trail.clear()
            self._right_trail.clear()
        self.update()

    def clear_circularity(self) -> None:
        self._left_trail.clear()
        self._right_trail.clear()
        self.update()

    def set_input_state(self, state: InputState) -> None:
        self._state = state
        if self._circularity_enabled:
            lnx = (state.lx - 127.5) / 127.5
            lny = (state.ly - 127.5) / 127.5
            rnx = (state.rx - 127.5) / 127.5
            rny = (state.ry - 127.5) / 127.5
            if not self._left_trail or abs(lnx - self._left_trail[-1][0]) > 0.03 or abs(lny - self._left_trail[-1][1]) > 0.03:
                self._left_trail.append((lnx, lny))
                if len(self._left_trail) > 400:
                    self._left_trail.pop(0)
            if not self._right_trail or abs(rnx - self._right_trail[-1][0]) > 0.03 or abs(rny - self._right_trail[-1][1]) > 0.03:
                self._right_trail.append((rnx, rny))
                if len(self._right_trail) > 400:
                    self._right_trail.pop(0)
        self.update()

    def set_lightbar_color(self, r: int, g: int, b: int) -> None:
        self._lightbar_color = QColor(r, g, b)
        self.update()

    def paintEvent(self, event) -> None:  # type: ignore[override]
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)

        w = self.width()
        h = self.height()

        # Logical coordinate system 600x400 centered
        scale = min(w / 600.0, h / 400.0)
        p.translate(w / 2.0, h / 2.0)
        p.scale(scale, scale)
        p.translate(-300.0, -200.0)

        s = self._state
        accent = self._lightbar_color
        active_fill = QColor(0, 168, 255)
        dim_fill = QColor(42, 46, 56)
        border_col = QColor(88, 96, 114)

        # --- L2 / R2 Analog Trigger Bars above shoulders ---
        self._draw_trigger_bar(p, 115, 22, 90, 18, s.l2, "L2", active_fill)
        self._draw_trigger_bar(p, 395, 22, 90, 18, s.r2, "R2", active_fill)

        # --- L1 / R1 Bumpers ---
        self._draw_pill_button(p, 115, 50, 90, 22, "L1", s.l1, active_fill)
        self._draw_pill_button(p, 395, 50, 90, 22, "R1", s.r1, active_fill)

        # --- Controller Body Silhouette ---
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

        grad = QLinearGradient(0, 75, 0, 360)
        grad.setColorAt(0.0, QColor(34, 37, 46))
        grad.setColorAt(1.0, QColor(22, 24, 30))
        p.setPen(QPen(QColor(72, 78, 94), 2.5))
        p.setBrush(QBrush(grad))
        p.drawPath(body)

        # --- Touchpad ---
        tp_rect = QRectF(212, 88, 176, 86)
        tp_path = QPainterPath()
        tp_path.addRoundedRect(tp_rect, 12, 12)

        # Lightbar glow along touchpad edges
        glow_pen = QPen(accent, 4.0)
        p.setPen(glow_pen)
        p.setBrush(QColor(56, 60, 74) if s.touchpad_click else QColor(25, 28, 35))
        p.drawPath(tp_path)

        p.setPen(QPen(QColor(150, 160, 180), 1))
        p.setFont(QFont("Sans", 8))
        p.drawText(tp_rect.adjusted(0, 4, 0, 0), Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignTop, "TOUCHPAD")

        # Draw live touchpad finger dots
        for slot, (active, tx, ty) in s.touches.items():
            if active:
                px = tp_rect.left() + (tx / 1919.0) * tp_rect.width()
                py = tp_rect.top() + (ty / 1079.0) * tp_rect.height()
                p.setPen(Qt.PenStyle.NoPen)
                p.setBrush(QColor(0, 220, 255, 210) if slot == 0 else QColor(255, 160, 60, 210))
                p.drawEllipse(QPointF(px, py), 7, 7)

        # --- Create & Options ---
        self._draw_pill_button(p, 176, 94, 22, 12, "", s.create, active_fill, radius=6)
        self._draw_pill_button(p, 402, 94, 22, 12, "", s.options, active_fill, radius=6)
        p.setPen(QColor(145, 152, 170))
        p.setFont(QFont("Sans", 7))
        p.drawText(QRectF(165, 108, 44, 14), Qt.AlignmentFlag.AlignCenter, "CREATE")
        p.drawText(QRectF(391, 108, 44, 14), Qt.AlignmentFlag.AlignCenter, "OPTIONS")

        # --- PS Button ---
        p.setPen(QPen(QColor(120, 130, 150), 1.5))
        p.setBrush(active_fill if s.ps else dim_fill)
        p.drawEllipse(QPointF(300, 206), 13, 13)
        p.setPen(QColor(240, 244, 255))
        p.setFont(QFont("Sans", 8, QFont.Weight.Bold))
        p.drawText(QRectF(285, 194, 30, 24), Qt.AlignmentFlag.AlignCenter, "PS")

        # --- D-Pad ---
        cx, cy = 148, 155
        self._draw_dpad_dir(p, cx, cy - 26, 20, 20, "▲", s.dpad_y < 0, active_fill, dim_fill, border_col)
        self._draw_dpad_dir(p, cx, cy + 26, 20, 20, "▼", s.dpad_y > 0, active_fill, dim_fill, border_col)
        self._draw_dpad_dir(p, cx - 26, cy, 20, 20, "◀", s.dpad_x < 0, active_fill, dim_fill, border_col)
        self._draw_dpad_dir(p, cx + 26, cy, 20, 20, "▶", s.dpad_x > 0, active_fill, dim_fill, border_col)

        # --- Face Buttons (Triangle, Circle, Cross, Square) ---
        fx, fy = 452, 155
        self._draw_face_btn(p, fx, fy - 28, "△", QColor(64, 212, 156), s.triangle)
        self._draw_face_btn(p, fx + 28, fy, "○", QColor(244, 96, 108), s.circle)
        self._draw_face_btn(p, fx, fy + 28, "✕", QColor(96, 176, 255), s.cross)
        self._draw_face_btn(p, fx - 28, fy, "□", QColor(216, 128, 240), s.square)

        # --- Left & Right Analog Sticks ---
        self._draw_stick(p, 218, 212, s.lx, s.ly, s.l3, "L3", active_fill, self._left_trail)
        self._draw_stick(p, 382, 212, s.rx, s.ry, s.r3, "R3", active_fill, self._right_trail)

    def _draw_trigger_bar(
        self, p: QPainter, x: float, y: float, w: float, h: float, val: int, label: str, fill: QColor
    ) -> None:
        rect = QRectF(x, y, w, h)
        p.setPen(QPen(QColor(80, 88, 104), 1.5))
        p.setBrush(QColor(28, 30, 38))
        p.drawRoundedRect(rect, 5, 5)

        ratio = max(0.0, min(1.0, val / 255.0))
        if ratio > 0.01:
            fill_rect = QRectF(x + 1.5, y + 1.5, (w - 3.0) * ratio, h - 3.0)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(fill)
            p.drawRoundedRect(fill_rect, 4, 4)

        p.setPen(QColor(230, 235, 245))
        p.setFont(QFont("Sans", 8, QFont.Weight.Bold))
        p.drawText(rect, Qt.AlignmentFlag.AlignCenter, f"{label} ({int(ratio * 100)}%)")

    def _draw_pill_button(
        self,
        p: QPainter,
        x: float,
        y: float,
        w: float,
        h: float,
        label: str,
        pressed: bool,
        fill: QColor,
        radius: float = 7.0,
    ) -> None:
        rect = QRectF(x, y, w, h)
        p.setPen(QPen(QColor(95, 105, 125), 1.5))
        p.setBrush(fill if pressed else QColor(42, 46, 56))
        p.drawRoundedRect(rect, radius, radius)
        if label:
            p.setPen(QColor(240, 244, 255))
            p.setFont(QFont("Sans", 8, QFont.Weight.Bold))
            p.drawText(rect, Qt.AlignmentFlag.AlignCenter, label)

    def _draw_dpad_dir(
        self,
        p: QPainter,
        cx: float,
        cy: float,
        w: float,
        h: float,
        symbol: str,
        pressed: bool,
        active_fill: QColor,
        dim_fill: QColor,
        border: QColor,
    ) -> None:
        rect = QRectF(cx - w / 2, cy - h / 2, w, h)
        p.setPen(QPen(border, 1.5))
        p.setBrush(active_fill if pressed else dim_fill)
        p.drawRoundedRect(rect, 4, 4)

        r = 4.2
        if symbol == "▲":
            poly = QPolygonF([QPointF(cx, cy - r), QPointF(cx - r, cy + r * 0.75), QPointF(cx + r, cy + r * 0.75)])
        elif symbol == "▼":
            poly = QPolygonF([QPointF(cx, cy + r), QPointF(cx - r, cy - r * 0.75), QPointF(cx + r, cy - r * 0.75)])
        elif symbol == "◀":
            poly = QPolygonF([QPointF(cx - r, cy), QPointF(cx + r * 0.75, cy - r), QPointF(cx + r * 0.75, cy + r)])
        else:  # "▶"
            poly = QPolygonF([QPointF(cx + r, cy), QPointF(cx - r * 0.75, cy - r), QPointF(cx - r * 0.75, cy + r)])

        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(235, 240, 250))
        p.drawPolygon(poly)

    def _draw_face_btn(
        self, p: QPainter, cx: float, cy: float, symbol: str, symbol_color: QColor, pressed: bool
    ) -> None:
        p.setPen(QPen(symbol_color if pressed else QColor(90, 98, 118), 2.0))
        p.setBrush(symbol_color.darker(150) if pressed else QColor(38, 42, 52))
        p.drawEllipse(QPointF(cx, cy), 13, 13)

        fg = QColor(255, 255, 255) if pressed else symbol_color
        pen = QPen(fg, 1.8, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin)
        p.setPen(pen)
        p.setBrush(Qt.BrushStyle.NoBrush)

        if symbol == "△":
            r = 5.5
            tri = QPolygonF([
                QPointF(cx, cy - r * 0.9),
                QPointF(cx - r * 0.95, cy + r * 0.75),
                QPointF(cx + r * 0.95, cy + r * 0.75),
            ])
            p.drawPolygon(tri)
        elif symbol == "○":
            r = 5.2
            p.drawEllipse(QPointF(cx, cy), r, r)
        elif symbol == "✕":
            r = 4.6
            p.drawLine(QPointF(cx - r, cy - r), QPointF(cx + r, cy + r))
            p.drawLine(QPointF(cx + r, cy - r), QPointF(cx - r, cy + r))
        elif symbol == "□":
            r = 4.6
            p.drawRect(QRectF(cx - r, cy - r, r * 2, r * 2))

    def _draw_stick(
        self,
        p: QPainter,
        cx: float,
        cy: float,
        raw_x: int,
        raw_y: int,
        pressed: bool,
        label: str,
        fill: QColor,
        trail: Optional[List[Tuple[float, float]]] = None,
    ) -> None:
        outer_r = 28.0
        p.setPen(QPen(fill if pressed else QColor(88, 96, 116), 2.5))
        p.setBrush(QColor(26, 28, 34))
        p.drawEllipse(QPointF(cx, cy), outer_r, outer_r)

        # Crosshair lines
        p.setPen(QPen(QColor(52, 58, 72), 1))
        p.drawLine(QPointF(cx - outer_r + 4, cy), QPointF(cx + outer_r - 4, cy))
        p.drawLine(QPointF(cx, cy - outer_r + 4), QPointF(cx, cy + outer_r - 4))

        # Circularity trail
        if trail and len(trail) > 1:
            p.setPen(QPen(QColor(45, 212, 191, 180), 1.6))
            for i in range(1, len(trail)):
                x1, y1 = cx + trail[i - 1][0] * 24.0, cy + trail[i - 1][1] * 24.0
                x2, y2 = cx + trail[i][0] * 24.0, cy + trail[i][1] * 24.0
                p.drawLine(QPointF(x1, y1), QPointF(x2, y2))

        # Stick knob position (-1..1)
        nx = (raw_x - 127.5) / 127.5
        ny = (raw_y - 127.5) / 127.5
        kx = cx + nx * 14.0
        ky = cy + ny * 14.0

        p.setPen(QPen(QColor(140, 150, 170), 1.5))
        p.setBrush(fill if pressed else QColor(58, 64, 78))
        p.drawEllipse(QPointF(kx, ky), 12, 12)

        p.setPen(QColor(230, 235, 245))
        p.setFont(QFont("Sans", 7, QFont.Weight.Bold))
        p.drawText(QRectF(kx - 12, ky - 12, 24, 24), Qt.AlignmentFlag.AlignCenter, label)
