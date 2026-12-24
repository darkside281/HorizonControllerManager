"""System-wide virtual gamepad (uinput) remapper, shift layers, macros, and deadzone processor."""

from __future__ import annotations

import math
import threading
import time
from typing import Dict, List, Optional, Tuple

from evdev import AbsInfo, UInput, ecodes

from .backend import InputState

SOURCE_BUTTONS: List[Tuple[str, str, int]] = [
    ("cross", "Cross / A", ecodes.BTN_SOUTH),
    ("circle", "Circle / B", ecodes.BTN_EAST),
    ("square", "Square / X", ecodes.BTN_WEST),
    ("triangle", "Triangle / Y", ecodes.BTN_NORTH),
    ("l1", "L1 / LB", ecodes.BTN_TL),
    ("r1", "R1 / RB", ecodes.BTN_TR),
    ("l3", "L3 / LS", ecodes.BTN_THUMBL),
    ("r3", "R3 / RS", ecodes.BTN_THUMBR),
    ("create", "Create / View", ecodes.BTN_SELECT),
    ("options", "Options / Menu", ecodes.BTN_START),
    ("ps", "PS / Guide", ecodes.BTN_MODE),
    ("share", "Share / Capture", ecodes.KEY_RECORD),
]

DEFAULT_GAMEPAD_CODE: Dict[str, int] = {k: code for k, _lbl, code in SOURCE_BUTTONS}

GAMEPAD_TARGETS: List[Tuple[str, str]] = [
    ("Default", ""),
    ("Disabled", "gp:DISABLED"),
    ("Gamepad: Cross / A", "gp:BTN_SOUTH"),
    ("Gamepad: Circle / B", "gp:BTN_EAST"),
    ("Gamepad: Square / X", "gp:BTN_WEST"),
    ("Gamepad: Triangle / Y", "gp:BTN_NORTH"),
    ("Gamepad: L1 / LB", "gp:BTN_TL"),
    ("Gamepad: R1 / RB", "gp:BTN_TR"),
    ("Gamepad: L3 / LS", "gp:BTN_THUMBL"),
    ("Gamepad: R3 / RS", "gp:BTN_THUMBR"),
    ("Gamepad: Select / View", "gp:BTN_SELECT"),
    ("Gamepad: Start / Menu", "gp:BTN_START"),
    ("Gamepad: Guide / PS", "gp:BTN_MODE"),
]

KEY_MOUSE_TARGETS: List[Tuple[str, str]] = [
    ("Mouse: Left Click", "mouse:BTN_LEFT"),
    ("Mouse: Right Click", "mouse:BTN_RIGHT"),
    ("Mouse: Middle Click", "mouse:BTN_MIDDLE"),
    ("Key: Space", "key:KEY_SPACE"),
    ("Key: Enter", "key:KEY_ENTER"),
    ("Key: Esc", "key:KEY_ESC"),
    ("Key: Tab", "key:KEY_TAB"),
    ("Key: Left Shift", "key:KEY_LEFTSHIFT"),
    ("Key: Left Ctrl", "key:KEY_LEFTCTRL"),
    ("Key: E", "key:KEY_E"),
    ("Key: F", "key:KEY_F"),
    ("Key: Q", "key:KEY_Q"),
    ("Key: R", "key:KEY_R"),
    ("Key: W", "key:KEY_W"),
    ("Key: A", "key:KEY_A"),
    ("Key: S", "key:KEY_S"),
    ("Key: D", "key:KEY_D"),
    ("Key: 1", "key:KEY_1"),
    ("Key: 2", "key:KEY_2"),
    ("Key: 3", "key:KEY_3"),
    ("Key: 4", "key:KEY_4"),
    ("Key: Up Arrow", "key:KEY_UP"),
    ("Key: Down Arrow", "key:KEY_DOWN"),
    ("Key: Left Arrow", "key:KEY_LEFT"),
    ("Key: Right Arrow", "key:KEY_RIGHT"),
    ("Key: F5", "key:KEY_F5"),
    ("Key: F12", "key:KEY_F12"),
]

_AUX_KEY_CODES: List[int] = [
    ecodes.BTN_LEFT,
    ecodes.BTN_RIGHT,
    ecodes.BTN_MIDDLE,
    ecodes.KEY_SPACE,
    ecodes.KEY_ENTER,
    ecodes.KEY_ESC,
    ecodes.KEY_TAB,
    ecodes.KEY_LEFTSHIFT,
    ecodes.KEY_LEFTCTRL,
    ecodes.KEY_LEFTALT,
    ecodes.KEY_UP,
    ecodes.KEY_DOWN,
    ecodes.KEY_LEFT,
    ecodes.KEY_RIGHT,
    ecodes.KEY_1,
    ecodes.KEY_2,
    ecodes.KEY_3,
    ecodes.KEY_4,
    ecodes.KEY_A,
    ecodes.KEY_B,
    ecodes.KEY_C,
    ecodes.KEY_D,
    ecodes.KEY_E,
    ecodes.KEY_F,
    ecodes.KEY_G,
    ecodes.KEY_Q,
    ecodes.KEY_R,
    ecodes.KEY_S,
    ecodes.KEY_W,
    ecodes.KEY_X,
    ecodes.KEY_Y,
    ecodes.KEY_Z,
    ecodes.KEY_F1,
    ecodes.KEY_F5,
    ecodes.KEY_F12,
]


class VirtualRemapper:
    """Publishes processed deadzone/remapped/macro inputs to a virtual Linux uinput gamepad."""

    def __init__(self) -> None:
        self._ui: Optional[UInput] = None
        self._aux_ui: Optional[UInput] = None
        self._enabled = False
        self._swap_ab_xy = False
        self._shift_button = ""
        self._base_map: Dict[str, str] = {}
        self._shift_map: Dict[str, str] = {}
        self._macros: Dict[str, str] = {}
        self._prev_buttons: Dict[str, bool] = {}
        self._last_error = ""

    @property
    def is_running(self) -> bool:
        return self._enabled and self._ui is not None

    @property
    def last_error(self) -> str:
        return self._last_error

    def set_swap_ab_xy(self, swap: bool) -> None:
        self._swap_ab_xy = bool(swap)

    def configure_remapping(
        self,
        base_map: Dict[str, str],
        shift_map: Dict[str, str],
        shift_button: str,
        macros: Dict[str, str],
    ) -> None:
        self._base_map = dict(base_map)
        self._shift_map = dict(shift_map)
        self._shift_button = str(shift_button or "")
        self._macros = dict(macros)

    def start(self) -> Tuple[bool, str]:
        if self._ui is not None:
            self._enabled = True
            return True, "Virtual controller active"
        try:
            cap = {
                ecodes.EV_KEY: [
                    ecodes.BTN_SOUTH,
                    ecodes.BTN_EAST,
                    ecodes.BTN_NORTH,
                    ecodes.BTN_WEST,
                    ecodes.BTN_TL,
                    ecodes.BTN_TR,
                    ecodes.BTN_SELECT,
                    ecodes.BTN_START,
                    ecodes.BTN_MODE,
                    ecodes.BTN_THUMBL,
                    ecodes.BTN_THUMBR,
                ],
                ecodes.EV_ABS: [
                    (ecodes.ABS_X, AbsInfo(value=0, min=-32768, max=32767, fuzz=16, flat=128, resolution=0)),
                    (ecodes.ABS_Y, AbsInfo(value=0, min=-32768, max=32767, fuzz=16, flat=128, resolution=0)),
                    (ecodes.ABS_RX, AbsInfo(value=0, min=-32768, max=32767, fuzz=16, flat=128, resolution=0)),
                    (ecodes.ABS_RY, AbsInfo(value=0, min=-32768, max=32767, fuzz=16, flat=128, resolution=0)),
                    (ecodes.ABS_Z, AbsInfo(value=0, min=0, max=255, fuzz=0, flat=0, resolution=0)),
                    (ecodes.ABS_RZ, AbsInfo(value=0, min=0, max=255, fuzz=0, flat=0, resolution=0)),
                    (ecodes.ABS_HAT0X, AbsInfo(value=0, min=-1, max=1, fuzz=0, flat=0, resolution=0)),
                    (ecodes.ABS_HAT0Y, AbsInfo(value=0, min=-1, max=1, fuzz=0, flat=0, resolution=0)),
                ],
            }
            self._ui = UInput(
                cap,
                name="Horizon Virtual Controller",
                vendor=0x045E,
                product=0x028E,
                version=0x0110,
                bustype=ecodes.BUS_USB,
            )
            try:
                self._aux_ui = UInput(
                    {ecodes.EV_KEY: _AUX_KEY_CODES},
                    name="Horizon Virtual Macro & Key Mapper",
                    bustype=ecodes.BUS_USB,
                )
            except Exception:
                self._aux_ui = None
            self._enabled = True
            self._last_error = ""
            return True, "Virtual controller active"
        except Exception as exc:
            self._ui = None
            self._aux_ui = None
            self._enabled = False
            self._last_error = str(exc)
            return False, self._last_error

    def stop(self) -> None:
        self._enabled = False
        self._prev_buttons.clear()
        for dev in (self._ui, self._aux_ui):
            if dev is not None:
                try:
                    dev.close()
                except Exception:
                    pass
        self._ui = None
        self._aux_ui = None

    @staticmethod
    def _process_stick(raw_x: int, raw_y: int, cfg: Dict[str, object]) -> Tuple[int, int]:
        nx = max(-1.0, min(1.0, (raw_x - 127.5) / 127.5))
        ny = max(-1.0, min(1.0, (raw_y - 127.5) / 127.5))
        mode = str(cfg.get("mode", "Passthrough"))
        if mode != "Passthrough":
            dz = max(0.0, min(0.95, float(cfg.get("deadzone", 10)) / 100.0))
            sat = max(dz + 0.05, min(1.0, float(cfg.get("saturation", 100)) / 100.0)) if mode == "Advanced Deadzone" else 1.0
            mag = math.hypot(nx, ny)
            if mag <= dz or mag == 0.0:
                nx, ny = 0.0, 0.0
            else:
                scaled = min(1.0, (mag - dz) / max(1e-6, sat - dz))
                factor = scaled / mag
                nx *= factor
                ny *= factor
        ix = max(-32768, min(32767, int(round(nx * 32767))))
        iy = max(-32768, min(32767, int(round(ny * 32767))))
        return ix, iy

    @staticmethod
    def _process_trigger(raw_v: int, cfg: Dict[str, object]) -> int:
        v = max(0.0, min(1.0, raw_v / 255.0))
        mode = str(cfg.get("mode", "Passthrough"))
        if mode != "Passthrough":
            dz = max(0.0, min(0.95, float(cfg.get("deadzone", 5)) / 100.0))
            sat = max(dz + 0.05, min(1.0, float(cfg.get("saturation", 100)) / 100.0)) if mode == "Advanced Deadzone" else 1.0
            if v <= dz:
                v = 0.0
            else:
                v = min(1.0, (v - dz) / max(1e-6, sat - dz))
        return max(0, min(255, int(round(v * 255))))

    def _run_macro(self, steps_str: str) -> None:
        if not self.is_running:
            return
        tokens = [t.strip() for t in steps_str.split(",") if t.strip()]
        for tok in tokens:
            if not self.is_running:
                return
            if tok.isdigit() or tok.lower().endswith("ms"):
                ms_txt = tok.lower().rstrip("ms").strip()
                if ms_txt.isdigit():
                    time.sleep(min(2.0, int(ms_txt) / 1000.0))
                continue
            code = getattr(ecodes, tok.upper(), None)
            if code is None:
                continue
            target_ui = self._ui if tok.upper().startswith("BTN_") and tok.upper() not in ("BTN_LEFT", "BTN_RIGHT", "BTN_MIDDLE") else self._aux_ui
            if target_ui is None:
                continue
            try:
                target_ui.write(ecodes.EV_KEY, code, 1)
                target_ui.syn()
                time.sleep(0.035)
                target_ui.write(ecodes.EV_KEY, code, 0)
                target_ui.syn()
            except Exception:
                pass

    def _resolve_target(self, src: str, shift_active: bool) -> str:
        if shift_active:
            tgt = self._shift_map.get(src, "")
            if tgt:
                return tgt
        tgt = self._base_map.get(src, "")
        if tgt:
            return tgt
        if self._swap_ab_xy:
            swaps = {
                "cross": "gp:BTN_EAST",
                "circle": "gp:BTN_SOUTH",
                "square": "gp:BTN_NORTH",
                "triangle": "gp:BTN_WEST",
            }
            if src in swaps:
                return swaps[src]
        default_code = DEFAULT_GAMEPAD_CODE.get(src)
        if default_code == ecodes.KEY_RECORD:
            return "gp:DISABLED"
        return ""

    def update(self, state: InputState, dz_map: Dict[str, Dict[str, object]]) -> None:
        if not self.is_running or self._ui is None:
            return
        try:
            lx, ly = self._process_stick(state.lx, state.ly, dz_map.get("L3", {}))
            rx, ry = self._process_stick(state.rx, state.ry, dz_map.get("R3", {}))
            l2 = self._process_trigger(state.l2, dz_map.get("L2", {}))
            r2 = self._process_trigger(state.r2, dz_map.get("R2", {}))

            shift_active = bool(self._shift_button and getattr(state, self._shift_button, False))

            gp_out: Dict[int, int] = {
                ecodes.BTN_SOUTH: 0,
                ecodes.BTN_EAST: 0,
                ecodes.BTN_NORTH: 0,
                ecodes.BTN_WEST: 0,
                ecodes.BTN_TL: 0,
                ecodes.BTN_TR: 0,
                ecodes.BTN_SELECT: 0,
                ecodes.BTN_START: 0,
                ecodes.BTN_MODE: 0,
                ecodes.BTN_THUMBL: 0,
                ecodes.BTN_THUMBR: 0,
            }
            aux_changed = False

            for src, _lbl, default_code in SOURCE_BUTTONS:
                pressed = bool(getattr(state, src, False))
                was_pressed = self._prev_buttons.get(src, False)
                self._prev_buttons[src] = pressed

                # Suppress the held shift modifier itself from firing its normal action
                if shift_active and src == self._shift_button:
                    continue

                tgt = self._resolve_target(src, shift_active)
                if tgt == "gp:DISABLED":
                    continue
                if not tgt:
                    if default_code in gp_out and pressed:
                        gp_out[default_code] = 1
                elif tgt.startswith("gp:"):
                    code = getattr(ecodes, tgt[3:], None)
                    if code in gp_out and pressed:
                        gp_out[code] = 1
                elif tgt.startswith(("key:", "mouse:")):
                    if pressed != was_pressed and self._aux_ui is not None:
                        code = getattr(ecodes, tgt.split(":", 1)[1], None)
                        if code is not None:
                            self._aux_ui.write(ecodes.EV_KEY, code, int(pressed))
                            aux_changed = True
                elif tgt.startswith("macro:"):
                    if pressed and not was_pressed:
                        steps = self._macros.get(tgt[6:], "")
                        if steps:
                            threading.Thread(target=self._run_macro, args=(steps,), daemon=True).start()

            ui = self._ui
            ui.write(ecodes.EV_ABS, ecodes.ABS_X, lx)
            ui.write(ecodes.EV_ABS, ecodes.ABS_Y, ly)
            ui.write(ecodes.EV_ABS, ecodes.ABS_RX, rx)
            ui.write(ecodes.EV_ABS, ecodes.ABS_RY, ry)
            ui.write(ecodes.EV_ABS, ecodes.ABS_Z, l2)
            ui.write(ecodes.EV_ABS, ecodes.ABS_RZ, r2)
            ui.write(ecodes.EV_ABS, ecodes.ABS_HAT0X, int(state.dpad_x))
            ui.write(ecodes.EV_ABS, ecodes.ABS_HAT0Y, int(state.dpad_y))

            for code, val in gp_out.items():
                ui.write(ecodes.EV_KEY, code, val)
            ui.syn()
            if aux_changed and self._aux_ui is not None:
                self._aux_ui.syn()
        except Exception:
            pass
