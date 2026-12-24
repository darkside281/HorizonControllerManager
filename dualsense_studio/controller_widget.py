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
        self._kind = "dualsense"
        self._model = ""
        self._circularity_enabled = False
        self._left_trail: List[Tuple[float, float]] = []
        self._right_trail: List[Tuple[float, float]] = []

    def set_controller_kind(self, kind: str, model: str = "") -> None:
        self._kind = kind
        self._model = model
        self.clear_circularity()
        self.update()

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

        if self._kind == "none":
            p.setPen(QColor(148, 163, 184))
            p.setFont(QFont("Sans", 13, QFont.Weight.Bold))
            p.drawText(QRectF(0, 165, 600, 32), Qt.AlignmentFlag.AlignCenter, "No Controller Connected")
            p.setPen(QColor(100, 116, 139))
            p.setFont(QFont("Sans", 10))
            p.drawText(
                QRectF(0, 198, 600, 26),
                Qt.AlignmentFlag.AlignCenter,
                "Connect a controller via Bluetooth or USB",
            )
            return
        if self._kind == "xbox":
            self._paint_xbox(p)
            return
        if self._kind == "ps4":
            self._paint_ps4(p)
            return
        if self._kind == "ps3":
            self._paint_ps3(p)
            return
        if self._kind == "8bitdo":
            self._paint_8bitdo(p)
            return
        if self._kind == "razer":
            self._paint_razer(p)
            return
        if self._kind == "switch_pro":
            self._paint_switch_pro(p)
            return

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

        # DualSense two-tone V-seam lines
        p.setPen(QPen(QColor(60, 68, 84), 1.8))
        p.drawLine(QPointF(165, 84), QPointF(186, 250))
        p.drawLine(QPointF(435, 84), QPointF(414, 250))

        # --- Trapezoidal Touchpad ---
        tp_rect = QRectF(206, 86, 188, 84)
        tp_poly = QPolygonF([QPointF(206, 86), QPointF(394, 86), QPointF(382, 168), QPointF(218, 168)])

        # Lightbar glow along touchpad edges
        glow_pen = QPen(accent, 3.5)
        p.setPen(glow_pen)
        p.setBrush(QColor(56, 60, 74) if s.touchpad_click else QColor(25, 28, 35))
        p.drawPolygon(tp_poly)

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

        # --- PS Button & Mute Bar ---
        p.setPen(QPen(QColor(120, 130, 150), 1.5))
        p.setBrush(active_fill if s.ps else dim_fill)
        p.drawEllipse(QPointF(300, 202), 13, 13)
        p.setPen(QColor(240, 244, 255))
        p.setFont(QFont("Sans", 8, QFont.Weight.Bold))
        p.drawText(QRectF(285, 190, 30, 24), Qt.AlignmentFlag.AlignCenter, "PS")
        p.setPen(QPen(QColor(88, 96, 114), 1.4))
        p.setBrush(QColor(42, 46, 56))
        p.drawRoundedRect(QRectF(286, 224, 28, 7), 3, 3)

        # --- D-Pad ---
        self._draw_cross_dpad(p, 148, 155, 18, 52, s.dpad_x, s.dpad_y, active_fill, dim_fill, border_col)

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

    def _draw_cross_dpad(
        self,
        p: QPainter,
        cx: float,
        cy: float,
        arm_w: float,
        arm_l: float,
        dpad_x: int,
        dpad_y: int,
        active_fill: QColor,
        dim_fill: QColor,
        border: QColor,
    ) -> None:
        hw, hl = arm_w / 2.0, arm_l / 2.0
        cross = QPainterPath()
        cross.moveTo(cx - hw, cy - hl)
        cross.lineTo(cx + hw, cy - hl)
        cross.lineTo(cx + hw, cy - hw)
        cross.lineTo(cx + hl, cy - hw)
        cross.lineTo(cx + hl, cy + hw)
        cross.lineTo(cx + hw, cy + hw)
        cross.lineTo(cx + hw, cy + hl)
        cross.lineTo(cx - hw, cy + hl)
        cross.lineTo(cx - hw, cy + hw)
        cross.lineTo(cx - hl, cy + hw)
        cross.lineTo(cx - hl, cy - hw)
        cross.lineTo(cx - hw, cy - hw)
        cross.closeSubpath()

        p.setPen(QPen(border, 1.8))
        p.setBrush(dim_fill)
        p.drawPath(cross)

        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(active_fill)
        if dpad_y < 0:
            p.drawRoundedRect(QRectF(cx - hw + 1.5, cy - hl + 1.5, arm_w - 3.0, hl - hw), 3, 3)
        if dpad_y > 0:
            p.drawRoundedRect(QRectF(cx - hw + 1.5, cy + hw - 1.5, arm_w - 3.0, hl - hw), 3, 3)
        if dpad_x < 0:
            p.drawRoundedRect(QRectF(cx - hl + 1.5, cy - hw + 1.5, hl - hw, arm_w - 3.0), 3, 3)
        if dpad_x > 0:
            p.drawRoundedRect(QRectF(cx + hw - 1.5, cy - hw + 1.5, hl - hw, arm_w - 3.0), 3, 3)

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

    def _paint_xbox(self, p: QPainter) -> None:
        s = self._state
        model = self._model or "xbox_series"
        xbox_green = QColor(16, 124, 16)
        active_fill = QColor(34, 197, 94)
        dim_fill = QColor(42, 46, 56)
        border_col = QColor(88, 96, 114)

        # LT / RT Triggers
        self._draw_trigger_bar(p, 115, 22, 90, 18, s.l2, "LT", active_fill)
        self._draw_trigger_bar(p, 395, 22, 90, 18, s.r2, "RT", active_fill)

        # LB / RB Bumpers
        self._draw_pill_button(p, 115, 50, 90, 22, "LB", s.l1, active_fill)
        self._draw_pill_button(p, 395, 50, 90, 22, "RB", s.r1, active_fill)

        # Xbox Controller Body Silhouette (varies by model)
        body = QPainterPath()
        if model == "xbox_360":
            # Rounder shoulders, classic curved center, slightly thicker grips
            body.moveTo(126, 78)
            body.cubicTo(195, 74, 245, 78, 300, 78)
            body.cubicTo(355, 78, 405, 74, 474, 78)
            body.cubicTo(526, 86, 554, 150, 558, 242)
            body.cubicTo(560, 310, 538, 344, 498, 344)
            body.cubicTo(466, 344, 444, 308, 420, 268)
            body.quadTo(405, 250, 388, 250)
            body.quadTo(300, 246, 212, 250)
            body.quadTo(195, 250, 180, 268)
            body.cubicTo(156, 308, 134, 344, 102, 344)
            body.cubicTo(62, 344, 40, 310, 42, 242)
            body.cubicTo(46, 150, 74, 86, 126, 78)
        elif model == "xbox_one":
            # Slightly flatter upper shoulder bar, wider inner arch
            body.moveTo(130, 78)
            body.cubicTo(200, 77, 250, 82, 300, 82)
            body.cubicTo(350, 82, 400, 77, 470, 78)
            body.cubicTo(522, 82, 550, 145, 556, 240)
            body.cubicTo(560, 308, 540, 344, 502, 344)
            body.cubicTo(472, 344, 450, 314, 422, 270)
            body.quadTo(408, 252, 390, 252)
            body.quadTo(300, 242, 210, 252)
            body.quadTo(192, 252, 178, 270)
            body.cubicTo(150, 314, 128, 344, 98, 344)
            body.cubicTo(60, 344, 40, 308, 44, 240)
            body.cubicTo(50, 145, 78, 82, 130, 78)
        else:
            # Xbox Series X|S & Elite Series 2: subtle center dip, sculpted angled grips
            body.moveTo(132, 78)
            body.cubicTo(205, 76, 250, 88, 300, 88)
            body.cubicTo(350, 88, 395, 76, 468, 78)
            body.cubicTo(520, 82, 548, 145, 554, 240)
            body.cubicTo(558, 308, 540, 342, 504, 344)
            body.cubicTo(474, 346, 452, 316, 424, 272)
            body.quadTo(410, 252, 392, 252)
            body.quadTo(300, 238, 208, 252)
            body.quadTo(190, 252, 176, 272)
            body.cubicTo(148, 316, 126, 346, 96, 344)
            body.cubicTo(60, 342, 42, 308, 46, 240)
            body.cubicTo(52, 145, 80, 82, 132, 78)
        body.closeSubpath()

        grad = QLinearGradient(0, 75, 0, 345)
        grad.setColorAt(0.0, QColor(34, 37, 46))
        grad.setColorAt(1.0, QColor(22, 24, 30))
        p.setPen(QPen(QColor(72, 78, 94), 2.5))
        p.setBrush(QBrush(grad))
        p.drawPath(body)

        # Xbox Guide Button
        guide_y = 132 if model == "xbox_360" else 124
        if model == "xbox_360":
            # Classic 4-quadrant ring with Q1 lit green
            p.setPen(QPen(QColor(82, 92, 110), 2.5))
            p.setBrush(QColor(28, 32, 40))
            p.drawEllipse(QPointF(300, guide_y), 17, 17)
            p.setPen(QPen(QColor(74, 222, 128), 3.0))
            p.drawArc(QRectF(285, guide_y - 15, 30, 30), 95 * 16, 80 * 16)
        else:
            ring_col = QColor(74, 222, 128) if s.ps else (QColor(160, 170, 188) if model == "xbox_elite" else QColor(120, 130, 150))
            p.setPen(QPen(ring_col, 2.2 if model == "xbox_elite" else 2.0))
            p.setBrush(xbox_green if s.ps else QColor(28, 32, 40))
            p.drawEllipse(QPointF(300, guide_y), 15, 15)
        p.setPen(QColor(255, 255, 255) if s.ps else QColor(200, 210, 225))
        p.setFont(QFont("Sans", 9, QFont.Weight.Bold))
        p.drawText(QRectF(285, guide_y - 15, 30, 30), Qt.AlignmentFlag.AlignCenter, "X")

        # Center Buttons (varies by model)
        if model == "xbox_360":
            # Back and Start flanking the Guide button
            self._draw_pill_button(p, 242, 125, 24, 15, "◀", s.create, active_fill, radius=7)
            self._draw_pill_button(p, 334, 125, 24, 15, "▶", s.options, active_fill, radius=7)
        elif model in ("xbox_one", "xbox_elite"):
            # View & Menu (no Share button)
            self._draw_pill_button(p, 236, 154, 26, 16, "⧉", s.create, active_fill, radius=8)
            self._draw_pill_button(p, 338, 154, 26, 16, "☰", s.options, active_fill, radius=8)
            if model == "xbox_elite":
                # 3-LED profile indicator below Guide button
                for i, dx in enumerate((-10, 0, 10)):
                    p.setPen(Qt.PenStyle.NoPen)
                    p.setBrush(QColor(226, 232, 240) if i == 0 else QColor(64, 70, 84))
                    p.drawEllipse(QPointF(300 + dx, 158), 2.5, 2.5)
        else:
            # Xbox Series X|S: View, Share, Menu
            self._draw_pill_button(p, 232, 154, 26, 16, "⧉", s.create, active_fill, radius=8)
            self._draw_pill_button(p, 287, 174, 26, 16, "⇪", s.share, active_fill, radius=8)
            self._draw_pill_button(p, 342, 154, 26, 16, "☰", s.options, active_fill, radius=8)

        # Left Stick (Top-Left, Asymmetric Xbox Layout)
        self._draw_stick(p, 152, 148, s.lx, s.ly, s.l3, "LS", active_fill, self._left_trail)

        # D-Pad (Bottom-Left)
        cx, cy = 220, 214
        if model in ("xbox_series", "xbox_elite"):
            # Faceted circular Xbox dish behind D-Pad
            p.setPen(QPen(QColor(64, 70, 84), 1.5))
            p.setBrush(QColor(24, 27, 34))
            p.drawEllipse(QPointF(cx, cy), 33, 33)
        elif model == "xbox_360":
            # Classic round disc D-Pad base
            p.setPen(QPen(QColor(72, 78, 94), 1.5))
            p.setBrush(QColor(30, 34, 42))
            p.drawEllipse(QPointF(cx, cy), 31, 31)
        self._draw_cross_dpad(p, cx, cy, 17, 48, s.dpad_x, s.dpad_y, active_fill, dim_fill, border_col)

        # Elite rear paddle indicators (subtle labels along lower inner grips)
        if model == "xbox_elite":
            p.setPen(QPen(QColor(90, 98, 118), 1.2))
            p.setBrush(QColor(28, 32, 40))
            p.setFont(QFont("Sans", 7, QFont.Weight.Bold))
            for px, py, lbl in ((144, 274, "P1"), (130, 294, "P2"), (430, 274, "P3"), (444, 294, "P4")):
                p.drawRoundedRect(QRectF(px, py, 24, 14), 5, 5)
                p.drawText(QRectF(px, py, 24, 14), Qt.AlignmentFlag.AlignCenter, lbl)

        # Right Stick (Bottom-Right)
        self._draw_stick(p, 380, 214, s.rx, s.ry, s.r3, "RS", active_fill, self._right_trail)

        # Face Buttons (Y, B, A, X)
        fx, fy = 448, 148
        self._draw_xbox_face_btn(p, fx, fy - 26, "Y", QColor(250, 204, 21), s.triangle)
        self._draw_xbox_face_btn(p, fx + 26, fy, "B", QColor(248, 113, 113), s.circle)
        self._draw_xbox_face_btn(p, fx, fy + 26, "A", QColor(74, 222, 128), s.cross)
        self._draw_xbox_face_btn(p, fx - 26, fy, "X", QColor(96, 165, 250), s.square)

    def _paint_ps4(self, p: QPainter) -> None:
        s = self._state
        accent = self._lightbar_color
        active_fill = QColor(0, 168, 255)
        dim_fill = QColor(42, 46, 56)
        border_col = QColor(88, 96, 114)

        # L2 / R2 & L1 / R1
        self._draw_trigger_bar(p, 115, 22, 90, 18, s.l2, "L2", active_fill)
        self._draw_trigger_bar(p, 395, 22, 90, 18, s.r2, "R2", active_fill)
        self._draw_pill_button(p, 115, 50, 90, 22, "L1", s.l1, active_fill)
        self._draw_pill_button(p, 395, 50, 90, 22, "R1", s.r1, active_fill)

        # DualShock 4 Silhouette (tapered cylindrical grips, rounded shoulders)
        body = QPainterPath()
        body.moveTo(124, 82)
        body.quadTo(300, 74, 476, 82)
        body.cubicTo(534, 92, 558, 228, 536, 326)
        body.cubicTo(522, 362, 476, 358, 452, 308)
        body.lineTo(412, 246)
        body.quadTo(300, 254, 188, 246)
        body.lineTo(148, 308)
        body.cubicTo(124, 358, 78, 362, 64, 326)
        body.cubicTo(42, 228, 66, 92, 124, 82)
        body.closeSubpath()

        grad = QLinearGradient(0, 75, 0, 360)
        grad.setColorAt(0.0, QColor(34, 37, 46))
        grad.setColorAt(1.0, QColor(22, 24, 30))
        p.setPen(QPen(QColor(72, 78, 94), 2.5))
        p.setBrush(QBrush(grad))
        p.drawPath(body)

        # Touchpad with DS4 Slim top lightbar slit
        tp_rect = QRectF(214, 90, 172, 82)
        tp_pressed = s.touchpad_click or any(t[0] for t in s.touches.values())
        p.setPen(QPen(accent if tp_pressed else QColor(88, 96, 114), 2.0))
        p.setBrush(QColor(22, 25, 32))
        p.drawRoundedRect(tp_rect, 8, 8)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(accent)
        p.drawRoundedRect(QRectF(228, 93, 144, 4), 2, 2)
        p.setPen(QColor(150, 160, 180))
        p.setFont(QFont("Sans", 8, QFont.Weight.Bold))
        p.drawText(tp_rect, Qt.AlignmentFlag.AlignCenter, "TOUCHPAD")

        for _slot, (active, tx, ty) in s.touches.items():
            if active:
                px = tp_rect.left() + 8 + (tx / 1919.0) * (tp_rect.width() - 16)
                py = tp_rect.top() + 8 + (ty / 1079.0) * (tp_rect.height() - 16)
                p.setPen(Qt.PenStyle.NoPen)
                p.setBrush(accent)
                p.drawEllipse(QPointF(px, py), 6, 6)

        # SHARE & OPTIONS (vertical-ish ovals flanking touchpad)
        self._draw_pill_button(p, 182, 102, 20, 26, "", s.create, active_fill, radius=9)
        p.setPen(QColor(150, 160, 180))
        p.setFont(QFont("Sans", 6, QFont.Weight.Bold))
        p.drawText(QRectF(172, 130, 40, 12), Qt.AlignmentFlag.AlignCenter, "SHARE")

        self._draw_pill_button(p, 398, 102, 20, 26, "", s.options, active_fill, radius=9)
        p.drawText(QRectF(388, 130, 40, 12), Qt.AlignmentFlag.AlignCenter, "OPTIONS")

        # Speaker grill dots above PS Button
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(72, 78, 94))
        for r_idx in range(2):
            for c_idx in range(5):
                p.drawEllipse(QPointF(286 + c_idx * 7, 183 + r_idx * 6), 1.5, 1.5)

        # PS Button
        p.setPen(QPen(active_fill if s.ps else border_col, 2.0))
        p.setBrush(active_fill if s.ps else dim_fill)
        p.drawEllipse(QPointF(300, 212), 13, 13)
        p.setPen(QColor(235, 240, 250))
        p.setFont(QFont("Sans", 8, QFont.Weight.Bold))
        p.drawText(QRectF(286, 198, 28, 28), Qt.AlignmentFlag.AlignCenter, "PS")

        # D-Pad, Face Buttons, Symmetric Sticks
        self._draw_cross_dpad(p, 148, 155, 18, 52, s.dpad_x, s.dpad_y, active_fill, dim_fill, border_col)

        fx, fy = 452, 155
        self._draw_face_btn(p, fx, fy - 28, "△", QColor(64, 212, 156), s.triangle)
        self._draw_face_btn(p, fx + 28, fy, "○", QColor(244, 96, 108), s.circle)
        self._draw_face_btn(p, fx, fy + 28, "✕", QColor(96, 176, 255), s.cross)
        self._draw_face_btn(p, fx - 28, fy, "□", QColor(216, 128, 240), s.square)

        self._draw_stick(p, 218, 212, s.lx, s.ly, s.l3, "L3", active_fill, self._left_trail)
        self._draw_stick(p, 382, 212, s.rx, s.ry, s.r3, "R3", active_fill, self._right_trail)
    def _paint_ps3(self, p: QPainter) -> None:
        s = self._state
        active_fill = QColor(0, 168, 255)
        dim_fill = QColor(42, 46, 56)
        border_col = QColor(88, 96, 114)

        # L2 / R2 & L1 / R1
        self._draw_trigger_bar(p, 115, 22, 90, 18, s.l2, "L2", active_fill)
        self._draw_trigger_bar(p, 395, 22, 90, 18, s.r2, "R2", active_fill)
        self._draw_pill_button(p, 115, 50, 90, 22, "L1", s.l1, active_fill)
        self._draw_pill_button(p, 395, 50, 90, 22, "R1", s.r1, active_fill)

        # DualShock 3 Silhouette (classic narrow center bridge, tapered grips)
        body = QPainterPath()
        body.moveTo(126, 86)
        body.quadTo(300, 96, 474, 86)
        body.cubicTo(530, 94, 554, 226, 532, 326)
        body.cubicTo(518, 360, 474, 356, 450, 306)
        body.lineTo(410, 242)
        body.quadTo(300, 246, 190, 242)
        body.lineTo(150, 306)
        body.cubicTo(126, 356, 82, 360, 68, 326)
        body.cubicTo(46, 226, 70, 94, 126, 86)
        body.closeSubpath()

        grad = QLinearGradient(0, 80, 0, 355)
        grad.setColorAt(0.0, QColor(34, 37, 46))
        grad.setColorAt(1.0, QColor(22, 24, 30))
        p.setPen(QPen(QColor(72, 78, 94), 2.5))
        p.setBrush(QBrush(grad))
        p.drawPath(body)

        # 4-LED Player Indicator at top center
        for i, dx in enumerate((-18, -6, 6, 18)):
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(248, 113, 113) if i == 0 else QColor(64, 70, 84))
            p.drawRoundedRect(QRectF(298 + dx, 102, 4, 6), 1.5, 1.5)

        # SELECT & START arrow flanking PS button
        self._draw_pill_button(p, 242, 134, 26, 12, "", s.create, active_fill, radius=4)
        p.setPen(QColor(150, 160, 180))
        p.setFont(QFont("Sans", 6, QFont.Weight.Bold))
        p.drawText(QRectF(235, 148, 40, 12), Qt.AlignmentFlag.AlignCenter, "SELECT")

        start_poly = QPolygonF([QPointF(334, 134), QPointF(358, 140), QPointF(334, 146)])
        p.setPen(QPen(border_col, 1.5))
        p.setBrush(active_fill if s.options else dim_fill)
        p.drawPolygon(start_poly)
        p.setPen(QColor(150, 160, 180))
        p.drawText(QRectF(325, 148, 40, 12), Qt.AlignmentFlag.AlignCenter, "START")

        # PS Button
        p.setPen(QPen(active_fill if s.ps else border_col, 2.0))
        p.setBrush(active_fill if s.ps else dim_fill)
        p.drawEllipse(QPointF(300, 178), 13, 13)
        p.setPen(QColor(235, 240, 250))
        p.setFont(QFont("Sans", 8, QFont.Weight.Bold))
        p.drawText(QRectF(286, 164, 28, 28), Qt.AlignmentFlag.AlignCenter, "PS")

        # D-Pad, Face Buttons, Symmetric Sticks
        self._draw_cross_dpad(p, 148, 155, 18, 52, s.dpad_x, s.dpad_y, active_fill, dim_fill, border_col)

        fx, fy = 452, 155
        self._draw_face_btn(p, fx, fy - 28, "△", QColor(64, 212, 156), s.triangle)
        self._draw_face_btn(p, fx + 28, fy, "○", QColor(244, 96, 108), s.circle)
        self._draw_face_btn(p, fx, fy + 28, "✕", QColor(96, 176, 255), s.cross)
        self._draw_face_btn(p, fx - 28, fy, "□", QColor(216, 128, 240), s.square)

        self._draw_stick(p, 218, 212, s.lx, s.ly, s.l3, "L3", active_fill, self._left_trail)
        self._draw_stick(p, 382, 212, s.rx, s.ry, s.r3, "R3", active_fill, self._right_trail)

    def _paint_8bitdo(self, p: QPainter) -> None:
        s = self._state
        model = self._model or "8bitdo_ultimate"
        accent = QColor(245, 158, 11)
        active_fill = QColor(251, 146, 60)
        dim_fill = QColor(42, 46, 56)
        border_col = QColor(88, 96, 114)

        # LT/RT & LB/RB (or L2/R2 & L1/R1)
        self._draw_trigger_bar(p, 115, 22, 90, 18, s.l2, "LT", active_fill)
        self._draw_trigger_bar(p, 395, 22, 90, 18, s.r2, "RT", active_fill)
        self._draw_pill_button(p, 115, 50, 90, 22, "LB", s.l1, active_fill)
        self._draw_pill_button(p, 395, 50, 90, 22, "RB", s.r1, active_fill)

        body = QPainterPath()
        if model == "8bitdo_sn30":
            # SNES-inspired rounded top bridge with ergonomic lower grips
            body.moveTo(135, 82)
            body.quadTo(300, 74, 465, 82)
            body.cubicTo(532, 86, 558, 180, 534, 316)
            body.cubicTo(520, 356, 474, 354, 450, 304)
            body.lineTo(412, 244)
            body.quadTo(300, 250, 188, 244)
            body.lineTo(150, 304)
            body.cubicTo(126, 354, 80, 356, 66, 316)
            body.cubicTo(42, 180, 68, 86, 135, 82)
        else:
            # 8BitDo Ultimate: clean Xbox-style sculpted contour
            body.moveTo(132, 80)
            body.cubicTo(205, 76, 250, 84, 300, 84)
            body.cubicTo(350, 84, 395, 76, 468, 80)
            body.cubicTo(520, 86, 548, 148, 552, 242)
            body.cubicTo(556, 310, 536, 344, 500, 344)
            body.cubicTo(470, 344, 448, 314, 422, 270)
            body.quadTo(408, 252, 390, 252)
            body.quadTo(300, 240, 210, 252)
            body.quadTo(192, 252, 178, 270)
            body.cubicTo(152, 314, 130, 344, 100, 344)
            body.cubicTo(64, 344, 44, 310, 48, 242)
            body.cubicTo(52, 148, 80, 86, 132, 80)
        body.closeSubpath()

        grad = QLinearGradient(0, 75, 0, 355)
        grad.setColorAt(0.0, QColor(34, 37, 46))
        grad.setColorAt(1.0, QColor(22, 24, 30))
        p.setPen(QPen(QColor(72, 78, 94), 2.5))
        p.setBrush(QBrush(grad))
        p.drawPath(body)

        if model == "8bitdo_sn30":
            # Symmetric sticks + Select/Start + Heart Home
            self._draw_pill_button(p, 248, 144, 32, 14, "SEL", s.create, active_fill, radius=7)
            self._draw_pill_button(p, 320, 144, 32, 14, "STR", s.options, active_fill, radius=7)
            p.setPen(QPen(accent if s.ps else border_col, 2.0))
            p.setBrush(accent if s.ps else dim_fill)
            p.drawEllipse(QPointF(300, 184), 11, 11)
            p.setPen(QColor(235, 240, 250))
            p.setFont(QFont("Sans", 8, QFont.Weight.Bold))
            p.drawText(QRectF(288, 172, 24, 24), Qt.AlignmentFlag.AlignCenter, "♡")

            self._draw_cross_dpad(p, 148, 155, 18, 50, s.dpad_x, s.dpad_y, active_fill, dim_fill, border_col)

            fx, fy = 452, 155
            self._draw_xbox_face_btn(p, fx, fy - 26, "X", QColor(96, 165, 250), s.triangle)
            self._draw_xbox_face_btn(p, fx + 26, fy, "A", QColor(248, 113, 113), s.circle)
            self._draw_xbox_face_btn(p, fx, fy + 26, "B", QColor(250, 204, 21), s.cross)
            self._draw_xbox_face_btn(p, fx - 26, fy, "Y", QColor(74, 222, 128), s.square)

            self._draw_stick(p, 218, 212, s.lx, s.ly, s.l3, "LS", active_fill, self._left_trail)
            self._draw_stick(p, 382, 212, s.rx, s.ry, s.r3, "RS", active_fill, self._right_trail)
        else:
            # 8BitDo Ultimate / Ultimate 2: grip seams, L4/R4, heart Home, PL/PR paddles
            p.setPen(QPen(QColor(58, 64, 78), 1.4))
            p.drawLine(QPointF(108, 190), QPointF(88, 326))
            p.drawLine(QPointF(492, 190), QPointF(512, 326))
            self._draw_pill_button(p, 210, 50, 30, 22, "L4", False, active_fill)
            self._draw_pill_button(p, 360, 50, 30, 22, "R4", False, active_fill)

            p.setPen(QPen(accent if s.ps else border_col, 2.0))
            p.setBrush(accent if s.ps else QColor(28, 32, 40))
            p.drawEllipse(QPointF(300, 120), 14, 14)
            p.setPen(QColor(255, 255, 255) if s.ps else QColor(200, 210, 225))
            p.setFont(QFont("Sans", 9, QFont.Weight.Bold))
            p.drawText(QRectF(286, 106, 28, 28), Qt.AlignmentFlag.AlignCenter, "♡")

            self._draw_pill_button(p, 242, 114, 22, 15, "−", s.create, active_fill, radius=7)
            self._draw_pill_button(p, 336, 114, 22, 15, "+", s.options, active_fill, radius=7)
            self._draw_pill_button(p, 266, 146, 22, 15, "▣", False, active_fill, radius=7)
            self._draw_pill_button(p, 312, 146, 22, 15, "★", s.share, active_fill, radius=7)

            self._draw_stick(p, 152, 148, s.lx, s.ly, s.l3, "LS", active_fill, self._left_trail)
            self._draw_cross_dpad(p, 220, 214, 17, 48, s.dpad_x, s.dpad_y, active_fill, dim_fill, border_col)

            self._draw_stick(p, 380, 214, s.rx, s.ry, s.r3, "RS", active_fill, self._right_trail)
            fx, fy = 448, 148
            self._draw_xbox_face_btn(p, fx, fy - 26, "Y", QColor(250, 204, 21), s.triangle)
            self._draw_xbox_face_btn(p, fx + 26, fy, "B", QColor(248, 113, 113), s.circle)
            self._draw_xbox_face_btn(p, fx, fy + 26, "A", QColor(74, 222, 128), s.cross)
            self._draw_xbox_face_btn(p, fx - 26, fy, "X", QColor(96, 165, 250), s.square)

            # PL / PR rear paddle badges
            p.setPen(QPen(QColor(88, 96, 114), 1.4))
            p.setBrush(QColor(28, 32, 42))
            p.setFont(QFont("Sans", 7, QFont.Weight.Bold))
            for px, lbl in ((262, "PL"), (312, "PR")):
                p.drawRoundedRect(QRectF(px, 276, 26, 15), 5, 5)
                p.drawText(QRectF(px, 276, 26, 15), Qt.AlignmentFlag.AlignCenter, lbl)

    def _paint_razer(self, p: QPainter) -> None:
        s = self._state
        model = self._model or "razer_wolverine"
        razer_green = QColor(68, 214, 44)
        active_fill = QColor(68, 214, 44)
        dim_fill = QColor(42, 46, 56)
        border_col = QColor(88, 96, 114)

        # Triggers & Bumpers + M1/M2 Extra Bumpers
        self._draw_trigger_bar(p, 115, 22, 90, 18, s.l2, "LT", active_fill)
        self._draw_trigger_bar(p, 395, 22, 90, 18, s.r2, "RT", active_fill)
        self._draw_pill_button(p, 100, 50, 76, 22, "LB", s.l1, active_fill)
        self._draw_pill_button(p, 182, 50, 34, 22, "M1", False, active_fill)
        self._draw_pill_button(p, 384, 50, 34, 22, "M2", False, active_fill)
        self._draw_pill_button(p, 424, 50, 76, 22, "RB", s.r1, active_fill)

        # Sculpted angular Razer silhouette
        body = QPainterPath()
        body.moveTo(130, 78)
        body.cubicTo(205, 76, 250, 86, 300, 86)
        body.cubicTo(350, 86, 395, 76, 470, 78)
        body.cubicTo(522, 82, 550, 145, 554, 240)
        body.cubicTo(558, 308, 538, 344, 502, 344)
        body.cubicTo(472, 344, 450, 314, 422, 270)
        body.quadTo(408, 252, 390, 252)
        body.quadTo(300, 240, 210, 252)
        body.quadTo(192, 252, 178, 270)
        body.cubicTo(150, 314, 128, 344, 98, 344)
        body.cubicTo(62, 344, 42, 308, 46, 240)
        body.cubicTo(50, 145, 78, 82, 130, 78)
        body.closeSubpath()

        grad = QLinearGradient(0, 75, 0, 345)
        grad.setColorAt(0.0, QColor(34, 37, 46))
        grad.setColorAt(1.0, QColor(22, 24, 30))
        p.setPen(QPen(QColor(72, 78, 94), 2.5))
        p.setBrush(QBrush(grad))
        p.drawPath(body)

        # Signature Razer Chroma green accent lines along inner grip edges
        p.setPen(QPen(razer_green, 2.0))
        p.drawLine(QPointF(168, 274), QPointF(126, 332))
        p.drawLine(QPointF(432, 274), QPointF(474, 332))

        if model == "razer_raiju":
            # Symmetric PlayStation-style Raiju layout + Quick Control Bar
            tp_rect = QRectF(216, 90, 168, 74)
            p.setPen(QPen(razer_green, 1.8))
            p.setBrush(QColor(22, 25, 32))
            p.drawRoundedRect(tp_rect, 8, 8)
            p.setPen(QColor(150, 160, 180))
            p.setFont(QFont("Sans", 8, QFont.Weight.Bold))
            p.drawText(tp_rect, Qt.AlignmentFlag.AlignCenter, "TOUCHPAD")

            self._draw_pill_button(p, 182, 102, 22, 24, "SH", s.create, active_fill, radius=7)
            self._draw_pill_button(p, 396, 102, 22, 24, "OP", s.options, active_fill, radius=7)

            p.setPen(QPen(razer_green if s.ps else border_col, 2.0))
            p.setBrush(razer_green.darker(150) if s.ps else dim_fill)
            p.drawEllipse(QPointF(300, 198), 13, 13)
            p.setPen(QColor(235, 240, 250))
            p.setFont(QFont("Sans", 8, QFont.Weight.Bold))
            p.drawText(QRectF(286, 184, 28, 28), Qt.AlignmentFlag.AlignCenter, "RZ")

            self._draw_cross_dpad(p, 148, 155, 18, 50, s.dpad_x, s.dpad_y, active_fill, dim_fill, border_col)

            fx, fy = 452, 155
            self._draw_face_btn(p, fx, fy - 28, "△", QColor(64, 212, 156), s.triangle)
            self._draw_face_btn(p, fx + 28, fy, "○", QColor(244, 96, 108), s.circle)
            self._draw_face_btn(p, fx, fy + 28, "✕", QColor(96, 176, 255), s.cross)
            self._draw_face_btn(p, fx - 28, fy, "□", QColor(216, 128, 240), s.square)

            self._draw_stick(p, 218, 212, s.lx, s.ly, s.l3, "L3", active_fill, self._left_trail)
            self._draw_stick(p, 382, 212, s.rx, s.ry, s.r3, "R3", active_fill, self._right_trail)
        else:
            # Razer Wolverine asymmetric layout + M3..M6 rear paddle indicators
            p.setPen(QPen(razer_green, 2.0))
            p.setBrush(razer_green.darker(150) if s.ps else QColor(28, 32, 40))
            p.drawEllipse(QPointF(300, 124), 15, 15)
            p.setPen(QColor(255, 255, 255) if s.ps else razer_green)
            p.setFont(QFont("Sans", 8, QFont.Weight.Bold))
            p.drawText(QRectF(285, 109, 30, 30), Qt.AlignmentFlag.AlignCenter, "RZ")

            self._draw_pill_button(p, 232, 154, 26, 16, "⧉", s.create, active_fill, radius=8)
            self._draw_pill_button(p, 287, 174, 26, 16, "⇪", s.share, active_fill, radius=8)
            self._draw_pill_button(p, 342, 154, 26, 16, "☰", s.options, active_fill, radius=8)

            self._draw_stick(p, 152, 148, s.lx, s.ly, s.l3, "LS", active_fill, self._left_trail)
            cx, cy = 220, 214
            p.setPen(QPen(QColor(64, 70, 84), 1.5))
            p.setBrush(QColor(24, 27, 34))
            p.drawEllipse(QPointF(cx, cy), 33, 33)
            self._draw_cross_dpad(p, cx, cy, 17, 48, s.dpad_x, s.dpad_y, active_fill, dim_fill, border_col)

            self._draw_stick(p, 380, 214, s.rx, s.ry, s.r3, "RS", active_fill, self._right_trail)
            fx, fy = 448, 148
            self._draw_xbox_face_btn(p, fx, fy - 26, "Y", QColor(250, 204, 21), s.triangle)
            self._draw_xbox_face_btn(p, fx + 26, fy, "B", QColor(248, 113, 113), s.circle)
            self._draw_xbox_face_btn(p, fx, fy + 26, "A", QColor(74, 222, 128), s.cross)
            self._draw_xbox_face_btn(p, fx - 26, fy, "X", QColor(96, 165, 250), s.square)

            # M3..M6 rear paddle indicators
            p.setPen(QPen(razer_green, 1.2))
            p.setBrush(QColor(24, 28, 36))
            p.setFont(QFont("Sans", 7, QFont.Weight.Bold))
            for px, py, lbl in ((144, 274, "M3"), (130, 294, "M4"), (430, 274, "M5"), (444, 294, "M6")):
                p.drawRoundedRect(QRectF(px, py, 24, 14), 5, 5)
                p.drawText(QRectF(px, py, 24, 14), Qt.AlignmentFlag.AlignCenter, lbl)

    def _paint_switch_pro(self, p: QPainter) -> None:
        s = self._state
        active_fill = QColor(239, 68, 68)
        dim_fill = QColor(42, 46, 56)
        border_col = QColor(88, 96, 114)

        # ZL / ZR & L / R
        self._draw_trigger_bar(p, 115, 22, 90, 18, s.l2, "ZL", active_fill)
        self._draw_trigger_bar(p, 395, 22, 90, 18, s.r2, "ZR", active_fill)
        self._draw_pill_button(p, 115, 50, 90, 22, "L", s.l1, active_fill)
        self._draw_pill_button(p, 395, 50, 90, 22, "R", s.r1, active_fill)

        # Nintendo Switch Pro Controller Silhouette
        body = QPainterPath()
        body.moveTo(132, 80)
        body.cubicTo(205, 76, 250, 82, 300, 82)
        body.cubicTo(350, 82, 395, 76, 468, 80)
        body.cubicTo(520, 84, 548, 146, 550, 240)
        body.cubicTo(552, 306, 534, 340, 498, 340)
        body.cubicTo(468, 340, 448, 310, 422, 268)
        body.quadTo(408, 250, 390, 250)
        body.quadTo(300, 242, 210, 250)
        body.quadTo(192, 250, 178, 268)
        body.cubicTo(152, 310, 132, 340, 102, 340)
        body.cubicTo(66, 340, 48, 306, 50, 240)
        body.cubicTo(52, 146, 80, 84, 132, 80)
        body.closeSubpath()

        grad = QLinearGradient(0, 75, 0, 345)
        grad.setColorAt(0.0, QColor(34, 37, 46))
        grad.setColorAt(1.0, QColor(22, 24, 30))
        p.setPen(QPen(QColor(72, 78, 94), 2.5))
        p.setBrush(QBrush(grad))
        p.drawPath(body)

        # Minus, Plus, Capture, Home
        self._draw_pill_button(p, 232, 126, 22, 14, "−", s.create, active_fill, radius=7)
        self._draw_pill_button(p, 346, 126, 22, 14, "+", s.options, active_fill, radius=7)
        self._draw_pill_button(p, 252, 162, 20, 16, "▣", s.share, active_fill, radius=4)
        p.setPen(QPen(active_fill if s.ps else border_col, 2.0))
        p.setBrush(active_fill.darker(150) if s.ps else dim_fill)
        p.drawEllipse(QPointF(336, 170), 11, 11)
        p.setPen(QColor(235, 240, 250))
        p.setFont(QFont("Sans", 8, QFont.Weight.Bold))
        p.drawText(QRectF(324, 158, 24, 24), Qt.AlignmentFlag.AlignCenter, "⌂")

        # 4-LED Player Indicator at bottom center
        for i, dx in enumerate((-18, -6, 6, 18)):
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(74, 222, 128) if i == 0 else QColor(64, 70, 84))
            p.drawRoundedRect(QRectF(298 + dx, 232, 4, 5), 1.5, 1.5)

        # Asymmetric Sticks + Connected Cross D-Pad + Nintendo Face Buttons (X/A/B/Y)
        self._draw_stick(p, 152, 148, s.lx, s.ly, s.l3, "LS", active_fill, self._left_trail)
        self._draw_cross_dpad(p, 220, 214, 17, 48, s.dpad_x, s.dpad_y, active_fill, dim_fill, border_col)

        self._draw_stick(p, 380, 214, s.rx, s.ry, s.r3, "RS", active_fill, self._right_trail)
        fx, fy = 448, 148
        self._draw_xbox_face_btn(p, fx, fy - 26, "X", QColor(226, 232, 240), s.triangle)
        self._draw_xbox_face_btn(p, fx + 26, fy, "A", QColor(248, 113, 113), s.circle)
        self._draw_xbox_face_btn(p, fx, fy + 26, "B", QColor(250, 204, 21), s.cross)
        self._draw_xbox_face_btn(p, fx - 26, fy, "Y", QColor(96, 165, 250), s.square)

    def _draw_xbox_face_btn(
        self, p: QPainter, cx: float, cy: float, letter: str, color: QColor, pressed: bool
    ) -> None:
        p.setPen(QPen(color if pressed else QColor(90, 98, 118), 2.0))
        p.setBrush(color.darker(150) if pressed else QColor(34, 38, 48))
        p.drawEllipse(QPointF(cx, cy), 12.5, 12.5)
        p.setPen(QColor(255, 255, 255) if pressed else color)
        p.setFont(QFont("Sans", 9, QFont.Weight.Bold))
        p.drawText(QRectF(cx - 12.5, cy - 12.5, 25, 25), Qt.AlignmentFlag.AlignCenter, letter)
