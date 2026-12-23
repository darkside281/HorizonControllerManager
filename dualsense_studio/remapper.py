"""System-wide virtual gamepad (uinput) remapper and deadzone/saturation processor."""

from __future__ import annotations

import math
from typing import Dict, Optional, Tuple

import evdev
from evdev import AbsInfo, UInput, ecodes

from .backend import InputState


class VirtualRemapper:
    """Publishes processed deadzone/remapped inputs to a virtual Linux uinput gamepad."""

    def __init__(self) -> None:
        self._ui: Optional[UInput] = None
        self._enabled = False
        self._swap_ab_xy = False
        self._last_error = ""

    @property
    def is_running(self) -> bool:
        return self._enabled and self._ui is not None

    @property
    def last_error(self) -> str:
        return self._last_error

    def set_swap_ab_xy(self, swap: bool) -> None:
        self._swap_ab_xy = bool(swap)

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
            self._enabled = True
            self._last_error = ""
            return True, "Virtual controller active"
        except Exception as exc:
            self._ui = None
            self._enabled = False
            self._last_error = str(exc)
            return False, self._last_error

    def stop(self) -> None:
        self._enabled = False
        if self._ui is not None:
            try:
                self._ui.close()
            except Exception:
                pass
            self._ui = None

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

    def update(self, state: InputState, dz_map: Dict[str, Dict[str, object]]) -> None:
        if not self.is_running or self._ui is None:
            return
        try:
            lx, ly = self._process_stick(state.lx, state.ly, dz_map.get("L3", {}))
            rx, ry = self._process_stick(state.rx, state.ry, dz_map.get("R3", {}))
            l2 = self._process_trigger(state.l2, dz_map.get("L2", {}))
            r2 = self._process_trigger(state.r2, dz_map.get("R2", {}))

            south = state.circle if self._swap_ab_xy else state.cross
            east = state.cross if self._swap_ab_xy else state.circle
            north = state.square if self._swap_ab_xy else state.triangle
            west = state.triangle if self._swap_ab_xy else state.square

            ui = self._ui
            ui.write(ecodes.EV_ABS, ecodes.ABS_X, lx)
            ui.write(ecodes.EV_ABS, ecodes.ABS_Y, ly)
            ui.write(ecodes.EV_ABS, ecodes.ABS_RX, rx)
            ui.write(ecodes.EV_ABS, ecodes.ABS_RY, ry)
            ui.write(ecodes.EV_ABS, ecodes.ABS_Z, l2)
            ui.write(ecodes.EV_ABS, ecodes.ABS_RZ, r2)
            ui.write(ecodes.EV_ABS, ecodes.ABS_HAT0X, int(state.dpad_x))
            ui.write(ecodes.EV_ABS, ecodes.ABS_HAT0Y, int(state.dpad_y))

            ui.write(ecodes.EV_KEY, ecodes.BTN_SOUTH, int(south))
            ui.write(ecodes.EV_KEY, ecodes.BTN_EAST, int(east))
            ui.write(ecodes.EV_KEY, ecodes.BTN_NORTH, int(north))
            ui.write(ecodes.EV_KEY, ecodes.BTN_WEST, int(west))
            ui.write(ecodes.EV_KEY, ecodes.BTN_TL, int(state.l1))
            ui.write(ecodes.EV_KEY, ecodes.BTN_TR, int(state.r1))
            ui.write(ecodes.EV_KEY, ecodes.BTN_SELECT, int(state.create))
            ui.write(ecodes.EV_KEY, ecodes.BTN_START, int(state.options))
            ui.write(ecodes.EV_KEY, ecodes.BTN_MODE, int(state.ps))
            ui.write(ecodes.EV_KEY, ecodes.BTN_THUMBL, int(state.l3))
            ui.write(ecodes.EV_KEY, ecodes.BTN_THUMBR, int(state.r3))
            ui.syn()
        except Exception:
            pass
