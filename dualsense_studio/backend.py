"""Backend for DualSense discovery, evdev input reading, battery, and dualsensectl control."""

from __future__ import annotations

import json
import os
import re
import select
import shutil
import subprocess
import sys
import time
import urllib.request
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import evdev
from evdev import ecodes
from PyQt6.QtCore import QObject, QThread, pyqtSignal


@dataclass
class ControllerDevice:
    serial: str
    connection: str  # "Bluetooth", "USB", or "Wireless Adapter"
    name: str = "DualSense Wireless Controller"
    kind: str = "dualsense"  # "dualsense", "ps4", "ps3", "xbox", "8bitdo", "razer", or "switch_pro"
    model: str = ""  # e.g. "xbox_series", "ps4_v2", "8bitdo_ultimate", "razer_wolverine"
    battery_level: Optional[int] = None
    battery_status: str = "unknown"
    firmware_info: str = ""
    gamepad_path: Optional[str] = None
    touchpad_path: Optional[str] = None
    motion_path: Optional[str] = None
    player_num: Optional[int] = None


@dataclass
class MotionState:
    ax: int = 0
    ay: int = 0
    az: int = 0
    gx: int = 0
    gy: int = 0
    gz: int = 0


@dataclass
class InputState:
    # Digital buttons
    cross: bool = False
    circle: bool = False
    triangle: bool = False
    square: bool = False
    l1: bool = False
    r1: bool = False
    l2_digital: bool = False
    r2_digital: bool = False
    create: bool = False
    options: bool = False
    ps: bool = False
    l3: bool = False
    r3: bool = False
    touchpad_click: bool = False
    share: bool = False

    # D-Pad (-1, 0, 1)
    dpad_x: int = 0
    dpad_y: int = 0

    # Analog sticks (0..255, center ~128)
    lx: int = 128
    ly: int = 128
    rx: int = 128
    ry: int = 128

    # Analog triggers (0..255)
    l2: int = 0
    r2: int = 0

    # Touchpad fingers: slot -> (active, x 0..1919, y 0..1079)
    touches: Dict[int, Tuple[bool, int, int]] = field(
        default_factory=lambda: {0: (False, 0, 0), 1: (False, 0, 0)}
    )


def _run_dualsensectl(args: List[str], serial: Optional[str] = None, timeout: float = 3.0) -> Tuple[int, str]:
    cmd = ["dualsensectl"]
    if serial:
        cmd.extend(["-d", serial])
    cmd.extend(args)
    try:
        proc = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=timeout,
            check=False,
        )
        out = (proc.stdout or proc.stderr or "").strip()
        return proc.returncode, out
    except Exception as exc:
        return 1, str(exc)


_XBOX_PRODUCT_MODELS = {
    # Xbox 360
    (0x045E, 0x028E): ("xbox_360", "Xbox 360 Controller"),
    (0x045E, 0x028F): ("xbox_360", "Xbox 360 Wireless Controller"),
    (0x045E, 0x0291): ("xbox_360", "Xbox 360 Wireless Controller"),
    (0x045E, 0x0719): ("xbox_360", "Xbox 360 Wireless Controller"),
    # Xbox One / One S / One X
    (0x045E, 0x02D1): ("xbox_one", "Xbox One Controller"),
    (0x045E, 0x02DD): ("xbox_one", "Xbox One Controller"),
    (0x045E, 0x02E0): ("xbox_one", "Xbox One S Controller"),
    (0x045E, 0x02EA): ("xbox_one", "Xbox One S Controller"),
    (0x045E, 0x02FD): ("xbox_one", "Xbox One S Controller"),
    (0x045E, 0x02FF): ("xbox_one", "Xbox One Controller"),
    # Xbox Elite / Series 2
    (0x045E, 0x02E3): ("xbox_elite", "Xbox Elite Controller"),
    (0x045E, 0x0B00): ("xbox_elite", "Xbox Elite Series 2"),
    (0x045E, 0x0B05): ("xbox_elite", "Xbox Elite Series 2"),
    (0x045E, 0x0B22): ("xbox_elite", "Xbox Elite Series 2"),
    # Xbox Series X|S
    (0x045E, 0x0B12): ("xbox_series", "Xbox Series X|S Controller"),
    (0x045E, 0x0B13): ("xbox_series", "Xbox Series X|S Controller"),
    (0x045E, 0x0B20): ("xbox_series", "Xbox Series X|S Controller"),
}


def _detect_xbox_model(dev: "evdev.InputDevice", keys: List[int]) -> Tuple[str, str]:
    """Identify the specific Xbox controller model from USB/BT IDs, name, and capabilities."""
    vendor = getattr(dev.info, "vendor", 0)
    product = getattr(dev.info, "product", 0)
    if (vendor, product) in _XBOX_PRODUCT_MODELS:
        return _XBOX_PRODUCT_MODELS[(vendor, product)]

    name_low = (dev.name or "").lower()
    if "elite" in name_low:
        return "xbox_elite", dev.name or "Xbox Elite Controller"
    if "360" in name_low:
        return "xbox_360", dev.name or "Xbox 360 Controller"
    if "series" in name_low:
        return "xbox_series", dev.name or "Xbox Series X|S Controller"
    if "one" in name_low:
        return "xbox_one", dev.name or "Xbox One Controller"
    if ecodes.KEY_RECORD in keys:
        return "xbox_series", "Xbox Series X|S Controller"
    return "xbox_series", dev.name or "Xbox Wireless Controller"


def list_controllers() -> List[ControllerDevice]:
    """Discover connected DualSense and Xbox controllers via dualsensectl and evdev."""
    rc, out = _run_dualsensectl(["-l"])
    devices: List[ControllerDevice] = []
    seen_serials = set()
    if rc == 0 and out:
        for line in out.splitlines():
            line = line.strip()
            m = re.match(r"^([0-9a-fA-F:]{17})\s+\(([^)]+)\)", line)
            if m:
                serial = m.group(1).lower()
                conn = m.group(2)
                devices.append(ControllerDevice(serial=serial, connection=conn, kind="dualsense"))
                seen_serials.add(serial)

    evdev_map: Dict[str, Dict[str, str]] = {}
    extra_devices: Dict[str, ControllerDevice] = {}
    try:
        for path in evdev.list_devices():
            try:
                dev = evdev.InputDevice(path)
                uniq = (dev.uniq or "").lower().strip()
                name_low = dev.name.lower()
                vendor = getattr(dev.info, "vendor", 0)
                product = getattr(dev.info, "product", 0)
                bustype = getattr(dev.info, "bustype", 0)
                conn = "Bluetooth" if bustype == 0x05 else "USB"

                if "dualsense" in name_low and uniq:
                    entry = evdev_map.setdefault(uniq, {})
                    if "touchpad" in name_low:
                        entry["touchpad"] = path
                    elif "motion" in name_low:
                        entry["motion"] = path
                    else:
                        entry["gamepad"] = path
                        entry["name"] = dev.name
                elif (
                    (vendor == 0x054C and product in (0x05C4, 0x09CC, 0x0BA0))
                    or "dualshock 4" in name_low
                    or (vendor == 0x054C and "wireless controller" in name_low and "dualsense" not in name_low)
                ):
                    serial = uniq or f"ps4-{Path(path).name}"
                    cdev = extra_devices.get(serial)
                    if cdev is None:
                        if product == 0x09CC:
                            ps4_name, ps4_model = "DualShock 4 (v2)", "ps4_v2"
                        elif product == 0x05C4:
                            ps4_name, ps4_model = "DualShock 4 (v1)", "ps4_v1"
                        else:
                            ps4_name, ps4_model = "DualShock 4 Wireless Controller", "ps4"
                        cdev = ControllerDevice(
                            serial=serial,
                            connection=conn,
                            name=ps4_name,
                            kind="ps4",
                            model=ps4_model,
                        )
                        extra_devices[serial] = cdev
                    if "touchpad" in name_low:
                        cdev.touchpad_path = path
                    elif "motion" in name_low:
                        cdev.motion_path = path
                    else:
                        caps = dev.capabilities()
                        if ecodes.BTN_SOUTH in caps.get(ecodes.EV_KEY, []):
                            cdev.gamepad_path = path
                elif (
                    (vendor == 0x054C and product in (0x0268, 0x042F))
                    or any(k in name_low for k in ("playstation(r)3", "playstation 3", "sixaxis", "dualshock 3"))
                ):
                    serial = uniq or f"ps3-{Path(path).name}"
                    cdev = extra_devices.get(serial)
                    if cdev is None:
                        cdev = ControllerDevice(
                            serial=serial,
                            connection=conn,
                            name="DualShock 3 (PS3) Controller",
                            kind="ps3",
                            model="ps3",
                        )
                        extra_devices[serial] = cdev
                    if "motion" in name_low:
                        cdev.motion_path = path
                    else:
                        caps = dev.capabilities()
                        if ecodes.BTN_SOUTH in caps.get(ecodes.EV_KEY, []):
                            cdev.gamepad_path = path
                        elif ecodes.EV_ABS in caps and ecodes.BTN_SOUTH not in caps.get(ecodes.EV_KEY, []):
                            cdev.motion_path = path
                elif (
                    (vendor == 0x057E and product == 0x2009)
                    or "pro controller" in name_low
                    or ("nintendo" in name_low and "switch" in name_low)
                ):
                    serial = uniq or f"switch-{Path(path).name}"
                    cdev = extra_devices.get(serial)
                    if cdev is None:
                        cdev = ControllerDevice(
                            serial=serial,
                            connection=conn,
                            name="Nintendo Switch Pro Controller",
                            kind="switch_pro",
                            model="switch_pro",
                        )
                        extra_devices[serial] = cdev
                    if "imu" in name_low or "motion" in name_low:
                        cdev.motion_path = path
                    else:
                        caps = dev.capabilities()
                        if ecodes.BTN_SOUTH in caps.get(ecodes.EV_KEY, []):
                            cdev.gamepad_path = path
                        elif ecodes.EV_ABS in caps and ecodes.BTN_SOUTH not in caps.get(ecodes.EV_KEY, []):
                            cdev.motion_path = path
                elif vendor == 0x2DC8 or any(k in name_low for k in ("8bitdo", "8bit")):
                    caps = dev.capabilities()
                    if ecodes.BTN_SOUTH not in caps.get(ecodes.EV_KEY, []):
                        continue
                    serial = uniq or f"8bitdo-{Path(path).name}"
                    if serial in seen_serials or serial in extra_devices:
                        continue
                    if any(k in name_low for k in ("sn30", "sf30", "pro+", "pro 2", "pro 3")):
                        b_model, b_name = "8bitdo_sn30", dev.name or "8BitDo SN30 / Pro"
                    else:
                        b_model, b_name = "8bitdo_ultimate", dev.name or "8BitDo Ultimate Controller"
                    extra_devices[serial] = ControllerDevice(
                        serial=serial,
                        connection=conn,
                        name=b_name,
                        kind="8bitdo",
                        model=b_model,
                        gamepad_path=path,
                    )
                elif vendor == 0x1532 or "razer" in name_low:
                    caps = dev.capabilities()
                    if ecodes.BTN_SOUTH not in caps.get(ecodes.EV_KEY, []):
                        continue
                    serial = uniq or f"razer-{Path(path).name}"
                    if serial in seen_serials or serial in extra_devices:
                        continue
                    if "raiju" in name_low:
                        r_model, r_name = "razer_raiju", dev.name or "Razer Raiju Controller"
                    else:
                        r_model, r_name = "razer_wolverine", dev.name or "Razer Wolverine Controller"
                    extra_devices[serial] = ControllerDevice(
                        serial=serial,
                        connection=conn,
                        name=r_name,
                        kind="razer",
                        model=r_model,
                        gamepad_path=path,
                    )
                elif any(k in name_low for k in ("xbox", "x-box", "microsoft")):
                    caps = dev.capabilities()
                    keys = caps.get(ecodes.EV_KEY, [])
                    if ecodes.BTN_SOUTH not in keys:
                        continue
                    serial = uniq or f"xbox-{Path(path).name}"
                    if serial in seen_serials or serial in extra_devices:
                        continue
                    phys_low = (dev.phys or "").lower()
                    if bustype == 0x05:
                        conn = "Bluetooth"
                    elif "xone" in phys_low or "gip" in phys_low:
                        conn = "Wireless Adapter"
                    else:
                        conn = "USB"
                    model_id, display_name = _detect_xbox_model(dev, keys)
                    extra_devices[serial] = ControllerDevice(
                        serial=serial,
                        connection=conn,
                        name=display_name,
                        kind="xbox",
                        model=model_id,
                        gamepad_path=path,
                    )
            except Exception:
                continue
    except Exception:
        pass

    for dev in devices:
        paths = evdev_map.get(dev.serial, {})
        dev.gamepad_path = paths.get("gamepad")
        dev.touchpad_path = paths.get("touchpad")
        dev.motion_path = paths.get("motion")
        if "name" in paths:
            dev.name = paths["name"]
        level, status = read_battery(dev.serial, dev.kind)
        dev.battery_level = level
        dev.battery_status = status

    for dev in extra_devices.values():
        if dev.serial in seen_serials:
            continue
        if not (dev.gamepad_path or dev.touchpad_path or dev.motion_path):
            continue
        level, status = read_battery(dev.serial, dev.kind)
        dev.battery_level = level
        dev.battery_status = status
        devices.append(dev)

    # Assign Player 1, 2, ... based on kernel joystick (jsN) / eventN order
    ordered = sorted(
        [d for d in devices if d.gamepad_path],
        key=lambda d: _gamepad_order_key(d.gamepad_path),
    )
    for idx, d in enumerate(ordered, start=1):
        d.player_num = idx

    devices.sort(key=lambda d: (d.player_num if d.player_num is not None else 999999))
    return devices


def _gamepad_order_key(gamepad_path: Optional[str]) -> Tuple[int, int]:
    """Return (js_num, event_num) for a gamepad evdev path so P1/P2 matches kernel order."""
    if not gamepad_path:
        return (999999, 999999)
    ev_name = Path(gamepad_path).name
    ev_m = re.search(r"(\d+)$", ev_name)
    ev_num = int(ev_m.group(1)) if ev_m else 999999
    js_num = 999999
    try:
        dev_dir = Path("/sys/class/input") / ev_name / "device"
        for entry in dev_dir.glob("js*"):
            m = re.match(r"js(\d+)$", entry.name)
            if m:
                js_num = min(js_num, int(m.group(1)))
    except Exception:
        pass
    return (js_num, ev_num)


def read_battery(serial: str, kind: str = "dualsense") -> Tuple[Optional[int], str]:
    """Read battery level and charging status from sysfs, dualsensectl, upower, or bluetoothctl."""
    ps_root = Path("/sys/class/power_supply")
    if ps_root.exists():
        serial_low = serial.lower()
        for entry in ps_root.iterdir():
            if serial_low and serial_low in entry.name.lower():
                try:
                    cap_text = (entry / "capacity").read_text().strip()
                    status_text = (entry / "status").read_text().strip().lower()
                    return int(cap_text), status_text
                except Exception:
                    pass

    if kind == "dualsense":
        rc, out = _run_dualsensectl(["battery"], serial=serial)
        if rc == 0 and out:
            parts = out.split()
            if parts and parts[0].isdigit():
                level = int(parts[0])
                status = parts[1].lower() if len(parts) > 1 else "unknown"
                return level, status
        return None, "unknown"

    # Xbox fallback: upower -d, then bluetoothctl info
    try:
        proc = subprocess.run(["upower", "-d"], capture_output=True, text=True, timeout=3.0, check=False)
        if proc.returncode == 0 and proc.stdout:
            blocks = proc.stdout.split("\nDevice:")
            for blk in blocks:
                if serial.lower() in blk.lower():
                    m = re.search(r"percentage:\s*(\d+)%", blk)
                    if m:
                        st_m = re.search(r"state:\s*([a-zA-Z-]+)", blk)
                        st = st_m.group(1).lower() if st_m else "discharging"
                        if st == "fully-charged":
                            st = "full"
                        return int(m.group(1)), st
    except Exception:
        pass

    if re.match(r"^[0-9a-fA-F:]{17}$", serial):
        try:
            proc = subprocess.run(
                ["bluetoothctl", "info", serial.upper()],
                capture_output=True,
                text=True,
                timeout=3.0,
                check=False,
            )
            if proc.returncode == 0 and proc.stdout:
                m = re.search(r"Battery Percentage:\s*0x[0-9a-fA-F]+\s*\((\d+)\)", proc.stdout)
                if m:
                    return int(m.group(1)), "discharging"
        except Exception:
            pass

    return None, "unknown"


def read_xbox_info(dev: ControllerDevice) -> str:
    ff_support = "No (use USB for Xbox rumble)" if dev.kind == "xbox" else "No"
    if dev.gamepad_path and os.path.exists(dev.gamepad_path):
        try:
            d = evdev.InputDevice(dev.gamepad_path)
            if ecodes.EV_FF in d.capabilities():
                ff_support = "Yes (EV_FF)"
            d.close()
        except Exception:
            pass
    lines = [
        f"Controller: {dev.name}",
        f"Serial / MAC: {dev.serial.upper()}",
        f"Connection: {dev.connection}",
        f"Input Device: {dev.gamepad_path or 'Unknown'}",
    ]
    if dev.touchpad_path:
        lines.append(f"Touchpad Device: {dev.touchpad_path}")
    if dev.motion_path:
        lines.append(f"Motion Device: {dev.motion_path}")
    lines.append(f"Rumble Support: {ff_support}")
    return "\n".join(lines)


def read_info(serial: str) -> str:
    rc, out = _run_dualsensectl(["info"], serial=serial)
    return out if rc == 0 else f"Unavailable ({out})"


UDEV_RULE_PATH = Path("/etc/udev/rules.d/70-dualsense-leds.rules")
_BASE_DIR = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent.parent))
INSTALL_UDEV_SCRIPT = _BASE_DIR / "install_udev_rules.sh"


def _find_led_sysfs_dir(serial: str) -> Optional[Path]:
    """Find the hid-playstation RGB LED sysfs directory for a controller serial."""
    leds_root = Path("/sys/class/leds")
    if not leds_root.exists():
        return None
    target = serial.lower().strip()
    for entry in leds_root.iterdir():
        if not entry.name.endswith(":rgb:indicator"):
            continue
        uevent = entry / "device" / "uevent"
        try:
            text = uevent.read_text()
            for line in text.splitlines():
                if line.startswith("HID_UNIQ=") and line.split("=", 1)[1].strip().lower() == target:
                    return entry
        except Exception:
            continue
    return None


def check_led_permissions(serial: Optional[str] = None) -> Tuple[bool, str]:
    """Check whether DualSense LED udev rules are installed and sysfs LEDs are writable."""
    rule_installed = UDEV_RULE_PATH.exists()
    if serial:
        led_dir = _find_led_sysfs_dir(serial)
        if led_dir is not None:
            mi_ok = os.access(led_dir / "multi_intensity", os.W_OK)
            br_ok = os.access(led_dir / "brightness", os.W_OK)
            if mi_ok and br_ok:
                return True, "LED permissions active"
            if rule_installed:
                return False, "udev rule exists, but sysfs LEDs are not writable yet (reconnect controller or re-apply)"
            return False, "LED udev rule not installed (sysfs LEDs are read-only)"
        sony_rgb = _find_hid_sony_rgb_leds(serial)
        if sony_rgb is not None:
            if all(os.access(p, os.W_OK) for p in sony_rgb.values()):
                return True, "LED permissions active"
            return False, "DualShock 4 LED sysfs is read-only (re-install udev rules to enable)"
    if rule_installed:
        return True, "udev rule installed"
    return False, "LED udev rule not installed"


def install_udev_rules_gui() -> Tuple[bool, str]:
    """Run install_udev_rules.sh via pkexec so the user can authenticate graphically."""
    if not INSTALL_UDEV_SCRIPT.exists():
        return False, f"Missing script: {INSTALL_UDEV_SCRIPT}"
    try:
        proc = subprocess.run(
            ["pkexec", str(INSTALL_UDEV_SCRIPT)],
            capture_output=True,
            text=True,
            timeout=60,
            check=False,
        )
        out = (proc.stdout or proc.stderr or "").strip()
        return proc.returncode == 0, out
    except Exception as exc:
        return False, str(exc)


def _read_os_release() -> Dict[str, str]:
    info: Dict[str, str] = {}
    os_release = Path("/etc/os-release")
    if not os_release.exists():
        return info
    try:
        for line in os_release.read_text().splitlines():
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            k, v = line.split("=", 1)
            info[k.strip()] = v.strip().strip('"').strip("'")
    except Exception:
        pass
    return info


def check_system_dependencies(serial: Optional[str] = None) -> Dict[str, object]:
    """Detect Linux distro, verify required tools/packages, and suggest install commands."""
    os_info = _read_os_release()
    distro_name = os_info.get("PRETTY_NAME") or os_info.get("NAME") or "Linux"
    distro_id = os_info.get("ID", "").lower()
    id_like = os_info.get("ID_LIKE", "").lower()

    checks: List[Tuple[str, bool, str]] = []
    missing_keys: List[str] = []

    for mod_name, key in (("PyQt6", "pyqt6"), ("evdev", "evdev")):
        try:
            __import__(mod_name)
            checks.append((mod_name, True, "installed"))
        except Exception:
            checks.append((mod_name, False, "missing"))
            missing_keys.append(key)

    for cmd_name in ("dualsensectl", "pkexec"):
        path = shutil.which(cmd_name)
        if path:
            checks.append((cmd_name, True, path))
        else:
            checks.append((cmd_name, False, "missing"))
            missing_keys.append(cmd_name)

    udev_ok, udev_msg = check_led_permissions(serial)
    checks.append(("LED udev rules", udev_ok, udev_msg))
    if not udev_ok:
        missing_keys.append("udev")

    fix_cmds: List[str] = []
    pkg_keys = [k for k in missing_keys if k != "udev"]
    if pkg_keys:
        if distro_id in ("arch", "cachyos", "endeavouros", "manjaro", "garuda") or "arch" in id_like:
            pac_map = {"pyqt6": "python-pyqt6", "evdev": "python-evdev", "pkexec": "polkit"}
            pac_pkgs = [pac_map[k] for k in pkg_keys if k in pac_map]
            if pac_pkgs:
                fix_cmds.append(f"sudo pacman -S --needed {' '.join(pac_pkgs)}")
            if "dualsensectl" in pkg_keys:
                aur = "yay" if shutil.which("yay") else ("paru" if shutil.which("paru") else "yay")
                fix_cmds.append(f"{aur} -S dualsensectl-git")
        elif distro_id in ("ubuntu", "debian", "pop", "linuxmint") or "debian" in id_like or "ubuntu" in id_like:
            apt_map = {
                "pyqt6": "python3-pyqt6",
                "evdev": "python3-evdev",
                "dualsensectl": "dualsensectl",
                "pkexec": "policykit-1",
            }
            apt_pkgs = [apt_map[k] for k in pkg_keys if k in apt_map]
            if apt_pkgs:
                fix_cmds.append(f"sudo apt update && sudo apt install -y {' '.join(apt_pkgs)}")
        elif distro_id in ("fedora", "nobara") or "fedora" in id_like:
            dnf_map = {
                "pyqt6": "python3-pyqt6",
                "evdev": "python3-evdev",
                "dualsensectl": "dualsensectl",
                "pkexec": "polkit",
            }
            dnf_pkgs = [dnf_map[k] for k in pkg_keys if k in dnf_map]
            if dnf_pkgs:
                fix_cmds.append(f"sudo dnf install -y {' '.join(dnf_pkgs)}")
        elif "suse" in distro_id or "suse" in id_like:
            zyp_map = {
                "pyqt6": "python3-qt6",
                "evdev": "python3-evdev",
                "dualsensectl": "dualsensectl",
                "pkexec": "polkit",
            }
            zyp_pkgs = [zyp_map[k] for k in pkg_keys if k in zyp_map]
            if zyp_pkgs:
                fix_cmds.append(f"sudo zypper install -y {' '.join(zyp_pkgs)}")
        else:
            fix_cmds.append(f"Install missing packages for {distro_name}: {', '.join(pkg_keys)}")

    if "udev" in missing_keys:
        fix_cmds.append(str(INSTALL_UDEV_SCRIPT))

    return {
        "distro": distro_name,
        "checks": checks,
        "all_ok": len(missing_keys) == 0,
        "fix_command": "\n".join(fix_cmds),
    }


def _parse_version(ver: str) -> Tuple[int, ...]:
    nums = re.findall(r"\d+", ver)
    return tuple(int(n) for n in nums) if nums else (0,)


def check_github_update(current_version: str) -> Tuple[bool, str, str]:
    """Query GitHub latest release; returns (update_available, latest_tag, release_url_or_error)."""
    url = "https://api.github.com/repos/darkside281/HorizonControllerManager/releases/latest"
    req = urllib.request.Request(
        url,
        headers={"Accept": "application/vnd.github+json", "User-Agent": "HorizonControllerManager"},
    )
    try:
        with urllib.request.urlopen(req, timeout=5) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        tag = str(data.get("tag_name", "")).strip()
        html_url = str(data.get("html_url", "https://github.com/darkside281/HorizonControllerManager/releases"))
        if not tag:
            return False, current_version, "No release tag found"
        is_newer = _parse_version(tag) > _parse_version(current_version)
        return is_newer, tag, html_url
    except Exception as exc:
        return False, current_version, str(exc)


class UpdateCheckWorker(QThread):
    """Background thread to check GitHub Releases without blocking the UI."""

    finished_check = pyqtSignal(bool, str, str)

    def __init__(self, current_version: str, parent: Optional[QObject] = None) -> None:
        super().__init__(parent)
        self.current_version = current_version

    def run(self) -> None:
        has_update, tag, detail = check_github_update(self.current_version)
        self.finished_check.emit(has_update, tag, detail)


def _find_hid_sony_rgb_leds(serial: str) -> Optional[Dict[str, Path]]:
    """Find hid-sony separate red/green/blue sysfs LEDs for a PS4 controller."""
    leds_root = Path("/sys/class/leds")
    if not leds_root.exists():
        return None
    target = serial.lower().strip()
    found: Dict[str, Path] = {}
    for entry in leds_root.iterdir():
        for ch in ("red", "green", "blue", "global"):
            if entry.name.endswith(f":{ch}"):
                uevent = entry / "device" / "uevent"
                try:
                    text = uevent.read_text()
                    for line in text.splitlines():
                        if line.startswith("HID_UNIQ=") and line.split("=", 1)[1].strip().lower() == target:
                            found[ch] = entry / "brightness"
                            break
                except Exception:
                    pass
    if all(k in found for k in ("red", "green", "blue")):
        return found
    return None


def set_lightbar(serial: str, r: int, g: int, b: int, brightness: int = 255, kind: str = "dualsense") -> Tuple[bool, str]:
    r = max(0, min(255, int(r)))
    g = max(0, min(255, int(g)))
    b = max(0, min(255, int(b)))
    brightness = max(0, min(255, int(brightness)))

    # Prefer kernel hid-playstation sysfs LED interface when writable
    led_dir = _find_led_sysfs_dir(serial)
    if led_dir is not None:
        mi_path = led_dir / "multi_intensity"
        br_path = led_dir / "brightness"
        if os.access(mi_path, os.W_OK) and os.access(br_path, os.W_OK):
            try:
                mi_path.write_text(f"{r} {g} {b}\n")
                br_path.write_text(f"{brightness}\n")
                return True, "Updated via sysfs"
            except Exception as exc:
                return False, str(exc)

    # Fallback for DualShock 4 on hid-sony (separate red/green/blue LEDs)
    sony_rgb = _find_hid_sony_rgb_leds(serial)
    if sony_rgb is not None:
        try:
            scale = brightness / 255.0
            if "global" in sony_rgb and os.access(sony_rgb["global"], os.W_OK):
                sony_rgb["global"].write_text("0\n" if (r == 0 and g == 0 and b == 0 or brightness == 0) else "1\n")
            for ch, val in (("red", int(r * scale)), ("green", int(g * scale)), ("blue", int(b * scale))):
                p = sony_rgb[ch]
                if os.access(p, os.W_OK):
                    p.write_text(f"{val}\n")
                else:
                    return False, "LED sysfs not writable (install udev rules)"
            return True, "Updated via hid-sony sysfs"
        except Exception as exc:
            return False, str(exc)

    if kind != "dualsense":
        return False, "Lightbar sysfs LED not found or not writable"

    if r == 0 and g == 0 and b == 0:
        rc, out = _run_dualsensectl(["lightbar", "off"], serial=serial)
    else:
        rc, out = _run_dualsensectl(["lightbar", str(r), str(g), str(b), str(brightness)], serial=serial)
    return rc == 0, out


def set_lightbar_state(serial: str, enabled: bool) -> Tuple[bool, str]:
    rc, out = _run_dualsensectl(["lightbar", "on" if enabled else "off"], serial=serial)
    return rc == 0, out


def set_player_leds(serial: str, number: int) -> Tuple[bool, str]:
    number = max(0, min(7, int(number)))
    rc, out = _run_dualsensectl(["player-leds", str(number)], serial=serial)
    return rc == 0, out


def set_mic_led(serial: str, state: str) -> Tuple[bool, str]:
    if state not in ("on", "off", "pulse"):
        state = "off"
    rc, out = _run_dualsensectl(["microphone-led", state], serial=serial)
    return rc == 0, out


def set_trigger_effect(serial: str, side: str, mode: str, params: List[int]) -> Tuple[bool, str]:
    if side not in ("left", "right", "both"):
        side = "both"
    args = ["trigger", side, mode] + [str(int(p)) for p in params]
    rc, out = _run_dualsensectl(args, serial=serial)
    return rc == 0, out


def set_speaker_state(serial: str, state: str) -> Tuple[bool, str]:
    if state not in ("internal", "headphone", "both"):
        state = "internal"
    rc, out = _run_dualsensectl(["speaker", state], serial=serial)
    return rc == 0, out


def set_volume(serial: str, volume: int) -> Tuple[bool, str]:
    volume = max(0, min(255, int(volume)))
    rc, out = _run_dualsensectl(["volume", str(volume)], serial=serial)
    return rc == 0, out


def set_microphone_state(serial: str, enabled: bool) -> Tuple[bool, str]:
    rc, out = _run_dualsensectl(["microphone", "on" if enabled else "off"], serial=serial)
    return rc == 0, out


def set_microphone_volume(serial: str, volume: int) -> Tuple[bool, str]:
    volume = max(0, min(255, int(volume)))
    rc, out = _run_dualsensectl(["microphone-volume", str(volume)], serial=serial)
    return rc == 0, out


def set_attenuation(serial: str, rumble: int, trigger: int) -> Tuple[bool, str]:
    rumble = max(0, min(7, int(rumble)))
    trigger = max(0, min(7, int(trigger)))
    rc, out = _run_dualsensectl(["attenuation", str(rumble), str(trigger)], serial=serial)
    return rc == 0, out


def power_off_controller(serial: str, kind: str = "dualsense") -> Tuple[bool, str]:
    if kind in ("xbox", "ps3", "ps4", "8bitdo", "razer", "switch_pro"):
        try:
            proc = subprocess.run(
                ["bluetoothctl", "disconnect", serial.upper()],
                capture_output=True,
                text=True,
                timeout=4.0,
                check=False,
            )
            out = (proc.stdout or proc.stderr or "").strip()
            return proc.returncode == 0, out
        except Exception as exc:
            return False, str(exc)
    rc, out = _run_dualsensectl(["power-off"], serial=serial)
    return rc == 0, out


class BluetoothReorderWorker(QThread):
    """Disconnect and reconnect Bluetooth controllers in the requested player order."""

    finished_reorder = pyqtSignal(bool, str)

    def __init__(self, ordered_serials: List[str], parent: Optional[QObject] = None) -> None:
        super().__init__(parent)
        self.ordered_serials = [s.upper() for s in ordered_serials]

    def run(self) -> None:
        try:
            for mac in self.ordered_serials:
                subprocess.run(
                    ["bluetoothctl", "disconnect", mac],
                    capture_output=True,
                    text=True,
                    timeout=5.0,
                    check=False,
                )
            time.sleep(0.8)
            failed: List[str] = []
            for idx, mac in enumerate(self.ordered_serials):
                if idx > 0:
                    time.sleep(1.0)
                proc = subprocess.run(
                    ["bluetoothctl", "connect", mac],
                    capture_output=True,
                    text=True,
                    timeout=8.0,
                    check=False,
                )
                if proc.returncode != 0:
                    failed.append(mac)
            if failed:
                self.finished_reorder.emit(False, f"Could not reconnect: {', '.join(failed)}")
            else:
                self.finished_reorder.emit(True, "Bluetooth controllers reordered")
        except Exception as exc:
            self.finished_reorder.emit(False, str(exc))


def trigger_rumble(gamepad_path: Optional[str], strong: int = 0x8000, weak: int = 0x8000, duration_ms: int = 350) -> bool:
    """Play a brief force-feedback rumble effect via evdev."""
    if not gamepad_path or not os.path.exists(gamepad_path):
        return False
    try:
        dev = evdev.InputDevice(gamepad_path)
        rumble = evdev.ff.Rumble(strong_magnitude=strong, weak_magnitude=weak)
        effect_type = evdev.ff.EffectType(ff_rumble_effect=rumble)
        effect = evdev.ff.Effect(
            ecodes.FF_RUMBLE,
            -1,
            0,
            evdev.ff.Trigger(0, 0),
            evdev.ff.Replay(duration_ms, 0),
            effect_type,
        )
        effect_id = dev.upload_effect(effect)
        dev.write(ecodes.EV_FF, effect_id, 1)
        time.sleep(duration_ms / 1000.0 + 0.05)
        dev.erase_effect(effect_id)
        dev.close()
        return True
    except Exception:
        return False


class EvdevReaderWorker(QThread):
    """Background thread reading DualSense gamepad, touchpad, and motion events without grabbing."""

    state_updated = pyqtSignal(object)  # emits InputState
    motion_updated = pyqtSignal(object)  # emits MotionState
    polling_updated = pyqtSignal(float, float)  # emits (hz, ms)
    activity_detected = pyqtSignal()
    device_disconnected = pyqtSignal(str)

    STICK_DEADZONE = 14
    TRIGGER_THRESHOLD = 10

    def __init__(
        self,
        gamepad_path: Optional[str],
        touchpad_path: Optional[str],
        motion_path: Optional[str] = None,
        parent: Optional[QObject] = None,
    ):
        super().__init__(parent)
        self.gamepad_path = gamepad_path
        self.touchpad_path = touchpad_path
        self.motion_path = motion_path
        self._running = True
        self.state = InputState()
        self.motion = MotionState()
        self._current_slot = 0
        self._last_motion_emit = 0.0
        self._abs_ranges: Dict[int, Tuple[int, int]] = {}
        self._xbox_bt_axes = False

    def stop(self) -> None:
        self._running = False

    def _norm_abs(self, code: int, val: int) -> int:
        lo, hi = self._abs_ranges.get(code, (0, 255))
        if hi <= lo:
            return max(0, min(255, val))
        norm = int(round(((val - lo) / float(hi - lo)) * 255.0))
        return max(0, min(255, norm))

    def _seed_initial_state(self, gp: Optional[evdev.InputDevice]) -> None:
        if not gp:
            return
        try:
            caps = gp.capabilities()
            abs_codes = [c[0] if isinstance(c, tuple) else c for c in caps.get(ecodes.EV_ABS, [])]
            self._xbox_bt_axes = (ecodes.ABS_GAS in abs_codes) or (ecodes.ABS_BRAKE in abs_codes)
            for code in abs_codes:
                info = gp.absinfo(code)
                self._abs_ranges[code] = (info.min, info.max)

            self.state.lx = self._norm_abs(ecodes.ABS_X, gp.absinfo(ecodes.ABS_X).value)
            self.state.ly = self._norm_abs(ecodes.ABS_Y, gp.absinfo(ecodes.ABS_Y).value)
            if self._xbox_bt_axes:
                self.state.rx = self._norm_abs(ecodes.ABS_Z, gp.absinfo(ecodes.ABS_Z).value)
                self.state.ry = self._norm_abs(ecodes.ABS_RZ, gp.absinfo(ecodes.ABS_RZ).value)
                self.state.l2 = self._norm_abs(ecodes.ABS_BRAKE, gp.absinfo(ecodes.ABS_BRAKE).value)
                self.state.r2 = self._norm_abs(ecodes.ABS_GAS, gp.absinfo(ecodes.ABS_GAS).value)
            else:
                self.state.rx = self._norm_abs(ecodes.ABS_RX, gp.absinfo(ecodes.ABS_RX).value)
                self.state.ry = self._norm_abs(ecodes.ABS_RY, gp.absinfo(ecodes.ABS_RY).value)
                self.state.l2 = self._norm_abs(ecodes.ABS_Z, gp.absinfo(ecodes.ABS_Z).value)
                self.state.r2 = self._norm_abs(ecodes.ABS_RZ, gp.absinfo(ecodes.ABS_RZ).value)
        except Exception:
            pass

    def run(self) -> None:
        gp: Optional[evdev.InputDevice] = None
        tp: Optional[evdev.InputDevice] = None
        mo: Optional[evdev.InputDevice] = None
        fds: Dict[int, Tuple[str, evdev.InputDevice]] = {}

        try:
            if self.gamepad_path and os.path.exists(self.gamepad_path):
                for attempt in range(6):
                    try:
                        gp = evdev.InputDevice(self.gamepad_path)
                        break
                    except PermissionError:
                        if attempt == 5 or not self._running:
                            raise
                        time.sleep(0.25)
                if gp is not None:
                    fds[gp.fd] = ("gp", gp)
                    self._seed_initial_state(gp)
            if self.touchpad_path and os.path.exists(self.touchpad_path):
                tp = evdev.InputDevice(self.touchpad_path)
                fds[tp.fd] = ("tp", tp)
            if self.motion_path and os.path.exists(self.motion_path):
                mo = evdev.InputDevice(self.motion_path)
                fds[mo.fd] = ("mo", mo)

            self.state_updated.emit(self.state)

            if not fds:
                return

            poll_times: List[float] = []
            last_poll_emit = time.monotonic()

            while self._running:
                r, _, _ = select.select(list(fds.keys()), [], [], 0.1)
                now = time.monotonic()
                if not r:
                    if poll_times and now - poll_times[-1] >= 0.8:
                        poll_times.clear()
                        self.polling_updated.emit(0.0, 0.0)
                    continue

                changed = False
                motion_changed = False
                user_touched = False

                for fd in r:
                    kind, dev = fds[fd]
                    try:
                        events = list(dev.read())
                    except OSError as exc:
                        self.device_disconnected.emit(str(exc))
                        return

                    for ev in events:
                        if kind == "gp":
                            if ev.type == ecodes.EV_SYN and ev.code == ecodes.SYN_REPORT:
                                poll_times.append(time.monotonic())
                            c, t = self._handle_gamepad_event(ev)
                            changed = changed or c
                            user_touched = user_touched or t
                        elif kind == "tp":
                            c, t = self._handle_touchpad_event(ev)
                            changed = changed or c
                            user_touched = user_touched or t
                        else:
                            if self._handle_motion_event(ev):
                                motion_changed = True

                if now - last_poll_emit >= 0.4:
                    last_poll_emit = now
                    if len(poll_times) >= 2:
                        span = poll_times[-1] - poll_times[0]
                        if span > 0:
                            hz = (len(poll_times) - 1) / span
                            self.polling_updated.emit(hz, 1000.0 / hz)
                        poll_times.clear()
                    elif poll_times and now - poll_times[-1] >= 0.8:
                        poll_times.clear()
                        self.polling_updated.emit(0.0, 0.0)

                if user_touched:
                    self.activity_detected.emit()
                if changed:
                    self.state_updated.emit(self.state)
                if motion_changed:
                    now = time.monotonic()
                    if now - self._last_motion_emit >= 0.016:
                        self._last_motion_emit = now
                        self.motion_updated.emit(self.motion)
        finally:
            for dev in (gp, tp, mo):
                if dev is not None:
                    try:
                        dev.close()
                    except Exception:
                        pass

    def _handle_motion_event(self, ev: evdev.InputEvent) -> bool:
        if ev.type != ecodes.EV_ABS:
            return False
        code = ev.code
        val = ev.value
        if code == ecodes.ABS_X:
            self.motion.ax = val
        elif code == ecodes.ABS_Y:
            self.motion.ay = val
        elif code == ecodes.ABS_Z:
            self.motion.az = val
        elif code == ecodes.ABS_RX:
            self.motion.gx = val
        elif code == ecodes.ABS_RY:
            self.motion.gy = val
        elif code == ecodes.ABS_RZ:
            self.motion.gz = val
        else:
            return False
        return True

    def _handle_gamepad_event(self, ev: evdev.InputEvent) -> Tuple[bool, bool]:
        changed = False
        touched = False
        val = ev.value

        if ev.type == ecodes.EV_KEY:
            pressed = bool(val)
            code = ev.code
            if code == ecodes.BTN_SOUTH:
                self.state.cross = pressed
            elif code == ecodes.BTN_EAST:
                self.state.circle = pressed
            elif code == ecodes.BTN_NORTH:
                self.state.triangle = pressed
            elif code == ecodes.BTN_WEST:
                self.state.square = pressed
            elif code == ecodes.BTN_TL:
                self.state.l1 = pressed
            elif code == ecodes.BTN_TR:
                self.state.r1 = pressed
            elif code == ecodes.BTN_TL2:
                self.state.l2_digital = pressed
            elif code == ecodes.BTN_TR2:
                self.state.r2_digital = pressed
            elif code == ecodes.BTN_SELECT:
                self.state.create = pressed
            elif code == ecodes.BTN_START:
                self.state.options = pressed
            elif code == ecodes.BTN_MODE:
                self.state.ps = pressed
            elif code == ecodes.BTN_THUMBL:
                self.state.l3 = pressed
            elif code == ecodes.BTN_THUMBR:
                self.state.r3 = pressed
            elif code == ecodes.KEY_RECORD:
                self.state.share = pressed
            elif code == getattr(ecodes, "BTN_DPAD_UP", -1):
                self.state.dpad_y = -1 if pressed else (1 if self.state.dpad_y > 0 else 0)
            elif code == getattr(ecodes, "BTN_DPAD_DOWN", -1):
                self.state.dpad_y = 1 if pressed else (-1 if self.state.dpad_y < 0 else 0)
            elif code == getattr(ecodes, "BTN_DPAD_LEFT", -1):
                self.state.dpad_x = -1 if pressed else (1 if self.state.dpad_x > 0 else 0)
            elif code == getattr(ecodes, "BTN_DPAD_RIGHT", -1):
                self.state.dpad_x = 1 if pressed else (-1 if self.state.dpad_x < 0 else 0)
            else:
                return False, False
            return True, True

        if ev.type == ecodes.EV_ABS:
            code = ev.code
            if code == ecodes.ABS_X:
                nval = self._norm_abs(code, val)
                changed = self.state.lx != nval
                self.state.lx = nval
                touched = abs(nval - 128) > self.STICK_DEADZONE
            elif code == ecodes.ABS_Y:
                nval = self._norm_abs(code, val)
                changed = self.state.ly != nval
                self.state.ly = nval
                touched = abs(nval - 128) > self.STICK_DEADZONE
            elif code == ecodes.ABS_RX or (self._xbox_bt_axes and code == ecodes.ABS_Z):
                nval = self._norm_abs(code, val)
                changed = self.state.rx != nval
                self.state.rx = nval
                touched = abs(nval - 128) > self.STICK_DEADZONE
            elif code == ecodes.ABS_RY or (self._xbox_bt_axes and code == ecodes.ABS_RZ):
                nval = self._norm_abs(code, val)
                changed = self.state.ry != nval
                self.state.ry = nval
                touched = abs(nval - 128) > self.STICK_DEADZONE
            elif (not self._xbox_bt_axes and code == ecodes.ABS_Z) or (self._xbox_bt_axes and code == ecodes.ABS_BRAKE):
                nval = self._norm_abs(code, val)
                changed = self.state.l2 != nval
                self.state.l2 = nval
                touched = nval > self.TRIGGER_THRESHOLD
            elif (not self._xbox_bt_axes and code == ecodes.ABS_RZ) or (self._xbox_bt_axes and code == ecodes.ABS_GAS):
                nval = self._norm_abs(code, val)
                changed = self.state.r2 != nval
                self.state.r2 = nval
                touched = nval > self.TRIGGER_THRESHOLD
            elif code == ecodes.ABS_HAT0X:
                changed = self.state.dpad_x != val
                self.state.dpad_x = val
                touched = val != 0
            elif code == ecodes.ABS_HAT0Y:
                changed = self.state.dpad_y != val
                self.state.dpad_y = val
                touched = val != 0
            return changed, touched

        return False, False

    def _handle_touchpad_event(self, ev: evdev.InputEvent) -> Tuple[bool, bool]:
        if ev.type == ecodes.EV_KEY:
            if ev.code == ecodes.BTN_LEFT:
                self.state.touchpad_click = bool(ev.value)
                return True, True
            if ev.code == ecodes.BTN_TOUCH:
                if ev.value == 0:
                    self.state.touches[0] = (False, self.state.touches[0][1], self.state.touches[0][2])
                    self.state.touches[1] = (False, self.state.touches[1][1], self.state.touches[1][2])
                return True, bool(ev.value)

        if ev.type == ecodes.EV_ABS:
            if ev.code == ecodes.ABS_MT_SLOT:
                self._current_slot = 0 if ev.value == 0 else 1
                return False, False
            active, x, y = self.state.touches.get(self._current_slot, (False, 0, 0))
            if ev.code == ecodes.ABS_MT_TRACKING_ID:
                if ev.value < 0:
                    self.state.touches[self._current_slot] = (False, x, y)
                    return True, False
                else:
                    self.state.touches[self._current_slot] = (True, x, y)
                    return True, True
            if ev.code == ecodes.ABS_MT_POSITION_X:
                self.state.touches[self._current_slot] = (True, ev.value, y)
                return True, True
            if ev.code == ecodes.ABS_MT_POSITION_Y:
                self.state.touches[self._current_slot] = (True, x, ev.value)
                return True, True

        return False, False
