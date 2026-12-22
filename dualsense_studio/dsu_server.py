"""CemuHook / DSU UDP server for streaming DualSense motion and input to emulators (Ryujinx, Dolphin, Cemu)."""

from __future__ import annotations

import socket
import struct
import threading
import time
import zlib
from typing import Dict, Optional, Tuple

from .backend import ControllerDevice, InputState, MotionState

DSU_VERSION = 1001
MSG_VERSION = 0x100000
MSG_PORTS = 0x100001
MSG_DATA = 0x100002


def _build_packet(msg_type: int, payload: bytes, server_id: int = 0x48434D31) -> bytes:
    body = struct.pack("<I", msg_type) + payload
    header_no_crc = struct.pack("<4sHHII", b"DSUS", DSU_VERSION, len(body), 0, server_id)
    raw = header_no_crc + body
    crc = zlib.crc32(raw) & 0xFFFFFFFF
    return raw[:8] + struct.pack("<I", crc) + raw[12:]


def _mac_bytes(serial: str) -> bytes:
    parts = serial.split(":")
    if len(parts) == 6:
        try:
            return bytes(int(p, 16) for p in parts)
        except ValueError:
            pass
    return b"\x00\x00\x00\x00\x00\x00"


def _dsu_battery(level: Optional[int], status: str) -> int:
    if status == "charging":
        return 0xEE
    if status == "full":
        return 0xEF
    if level is None:
        return 0x00
    if level >= 80:
        return 0x05
    if level >= 60:
        return 0x04
    if level >= 40:
        return 0x03
    if level >= 20:
        return 0x02
    return 0x01


class DsuServer:
    """Background UDP server implementing the CemuHook/DSU protocol on slot 0."""

    def __init__(self, host: str = "127.0.0.1", port: int = 26760) -> None:
        self.host = host
        self.port = port
        self._sock: Optional[socket.socket] = None
        self._running = False
        self._thread: Optional[threading.Thread] = None
        self._lock = threading.Lock()

        self._device: Optional[ControllerDevice] = None
        self._input = InputState()
        self._motion = MotionState()
        self._packet_counter = 0

        # client_addr -> last_seen_monotonic
        self._subscribers: Dict[Tuple[str, int], float] = {}

    def is_running(self) -> bool:
        return self._running

    def subscriber_count(self) -> int:
        now = time.monotonic()
        with self._lock:
            stale = [addr for addr, ts in self._subscribers.items() if now - ts > 5.0]
            for addr in stale:
                del self._subscribers[addr]
            return len(self._subscribers)

    def update_device(self, device: Optional[ControllerDevice]) -> None:
        with self._lock:
            self._device = device

    def update_input(self, state: InputState) -> None:
        with self._lock:
            self._input = state

    def update_motion(self, motion: MotionState) -> None:
        with self._lock:
            self._motion = motion

    def start(self, host: str, port: int) -> Tuple[bool, str]:
        self.stop()
        self.host = host
        self.port = port
        try:
            sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            sock.bind((self.host, self.port))
            sock.settimeout(0.01)
            self._sock = sock
            self._running = True
            self._thread = threading.Thread(target=self._serve_loop, daemon=True)
            self._thread.start()
            return True, f"Listening on {self.host}:{self.port}"
        except Exception as exc:
            self._sock = None
            self._running = False
            return False, str(exc)

    def stop(self) -> None:
        self._running = False
        if self._thread is not None:
            self._thread.join(timeout=0.5)
            self._thread = None
        if self._sock is not None:
            try:
                self._sock.close()
            except Exception:
                pass
            self._sock = None
        with self._lock:
            self._subscribers.clear()

    def _serve_loop(self) -> None:
        last_send = 0.0
        while self._running and self._sock is not None:
            try:
                data, addr = self._sock.recvfrom(1024)
                self._handle_request(data, addr)
            except socket.timeout:
                pass
            except OSError:
                break

            now = time.monotonic()
            if now - last_send >= 0.008:  # ~125 Hz
                last_send = now
                self._broadcast_data(now)

    def _handle_request(self, data: bytes, addr: Tuple[str, int]) -> None:
        if len(data) < 20 or data[:4] != b"DSUC" or self._sock is None:
            return
        msg_type = struct.unpack_from("<I", data, 16)[0]

        if msg_type == MSG_VERSION:
            pkt = _build_packet(MSG_VERSION, struct.pack("<H", DSU_VERSION))
            self._sock.sendto(pkt, addr)

        elif msg_type == MSG_PORTS:
            if len(data) < 24:
                return
            count = min(4, struct.unpack_from("<i", data, 20)[0])
            for i in range(count):
                if 24 + i >= len(data):
                    break
                slot = data[24 + i]
                pkt = _build_packet(MSG_PORTS, self._build_slot_meta(slot) + b"\x00")
                self._sock.sendto(pkt, addr)

        elif msg_type == MSG_DATA:
            with self._lock:
                self._subscribers[addr] = time.monotonic()

    def _build_slot_meta(self, slot: int) -> bytes:
        with self._lock:
            dev = self._device
        if slot == 0 and dev is not None:
            state = 2  # connected
            model = 2  # full gyro
            conn = 2 if dev.connection.lower() == "bluetooth" else 1
            mac = _mac_bytes(dev.serial)
            batt = _dsu_battery(dev.battery_level, dev.battery_status)
        else:
            state = 0
            model = 0
            conn = 0
            mac = b"\x00\x00\x00\x00\x00\x00"
            batt = 0
        return struct.pack("<BBBB6sB", slot, state, model, conn, mac, batt)

    def _broadcast_data(self, now: float) -> None:
        if self._sock is None:
            return
        with self._lock:
            stale = [addr for addr, ts in self._subscribers.items() if now - ts > 5.0]
            for addr in stale:
                del self._subscribers[addr]
            if not self._subscribers:
                return
            targets = list(self._subscribers.keys())
            dev = self._device
            s = self._input
            m = self._motion
            self._packet_counter = (self._packet_counter + 1) & 0xFFFFFFFF
            counter = self._packet_counter

        meta = self._build_slot_meta(0)
        is_conn = 1 if dev is not None else 0

        b1 = (
            (0x80 if s.dpad_x < 0 else 0)
            | (0x40 if s.dpad_y > 0 else 0)
            | (0x20 if s.dpad_x > 0 else 0)
            | (0x10 if s.dpad_y < 0 else 0)
            | (0x08 if s.options else 0)
            | (0x04 if s.r3 else 0)
            | (0x02 if s.l3 else 0)
            | (0x01 if s.create else 0)
        )
        b2 = (
            (0x80 if s.square else 0)
            | (0x40 if s.cross else 0)
            | (0x20 if s.circle else 0)
            | (0x10 if s.triangle else 0)
            | (0x08 if s.r1 else 0)
            | (0x04 if s.l1 else 0)
            | (0x02 if s.r2 > 20 else 0)
            | (0x01 if s.l2 > 20 else 0)
        )
        ps_btn = 1 if s.ps else 0
        tp_btn = 1 if s.touchpad_click else 0

        analog = struct.pack(
            "<12B",
            255 if s.dpad_x < 0 else 0,
            255 if s.dpad_y > 0 else 0,
            255 if s.dpad_x > 0 else 0,
            255 if s.dpad_y < 0 else 0,
            255 if s.square else 0,
            255 if s.cross else 0,
            255 if s.circle else 0,
            255 if s.triangle else 0,
            255 if s.r1 else 0,
            255 if s.l1 else 0,
            s.r2,
            s.l2,
        )

        touches = b""
        for slot in (0, 1):
            active, tx, ty = s.touches.get(slot, (False, 0, 0))
            touches += struct.pack("<BBHH", 1 if active else 0, slot, tx, ty)

        ts_us = int(now * 1_000_000)
        ax = m.ax / 8192.0
        ay = -m.ay / 8192.0
        az = m.az / 8192.0
        gx = m.gx / 1024.0
        gy = m.gy / 1024.0
        gz = m.gz / 1024.0

        payload = (
            meta
            + struct.pack("<BIBBBB", is_conn, counter, b1, b2, ps_btn, tp_btn)
            + struct.pack("<4B", s.lx, s.ly, s.rx, s.ry)
            + analog
            + touches
            + struct.pack("<Q6f", ts_us, ax, ay, az, gx, gy, gz)
        )
        pkt = _build_packet(MSG_DATA, payload)
        for addr in targets:
            try:
                self._sock.sendto(pkt, addr)
            except OSError:
                pass
