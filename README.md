<div align="center">

<img src="assets/logo.svg" width="128" alt="Horizon Controller Manager Logo" />

# Horizon Controller Manager

A clean, native **Linux controller manager & live input tester** built with PyQt6 — supporting **Sony DualSense, DualShock 4/3, Xbox (Series X|S, Elite, One, 360), Nintendo Switch Pro, 8BitDo, and Razer** controllers.

**100% Free & Open Source · No Ads or Telemetry · Built-in DSU Motion Server · AppImage & Flatpak · Linux (Kernel 5.12+)**

</div>

---

## Screenshots

<p align="center">
  <img src="assets/screenshots/dualsense-main.jpg" width="49%" alt="DualSense Live Input Tester & Colors" />
  <img src="assets/screenshots/xbox-deadzones.jpg" width="49%" alt="Xbox Series X|S & Deadzones" />
</p>

<p align="center">
  <img src="assets/screenshots/colors-leds.png" width="32%" alt="Colors & LEDs" />
  <img src="assets/screenshots/motion-dsu.png" width="32%" alt="Motion Sensors & DSU Server" />
  <img src="assets/screenshots/power-autooff.png" width="32%" alt="Power, Battery & Hardware Info" />
</p>

---

## Features
- **Multi-Controller Support & Custom Visuals**: Automatic detection and model-aware live graphics for **PS5 DualSense**, **PS4 DualShock 4**, **PS3 DualShock 3**, **Xbox (Series X|S, Elite, One, 360)**, **Nintendo Switch Pro**, **8BitDo (SN30/Pro & Ultimate)**, and **Razer (Wolverine & Raiju)**.
- **Live Input & Polling Rate Tester**: Real-time button, D-pad, analog stick (with drift % and circularity trace), trigger, 2-finger touchpad, accelerometer tilt, gyroscope, rumble, and live **Hz / ms polling rate** readout.
- **Deadzones & System-Wide Virtual Controller (`uinput`)**: Simple & Advanced deadzone/saturation curves with an optional virtual Xbox 360 `uinput` gamepad and **Nintendo ↔ Xbox (A/B & X/Y)** button swap.
- **Lights & Colors (DualSense & DualShock 4)**: Custom RGB picker, presets, **Horizon Logo Color Scheme** animated cycle, brightness control, Player LEDs, and Mic LED control.
- **Triggers & Audio (DualSense)**: Adaptive trigger effects (`feedback`, `weapon`, `bow`, `vibration`, `off`), motor attenuation (`0–7`), speaker output switching, and mic mute/volume.
- **Player Slot Tracking & Bluetooth Reordering**: `P1`, `P2`, `P3` badges matching Linux kernel order, plus right-click Bluetooth controller reordering.
- **CemuHook / DSU Motion Server**: Built-in UDP motion server (`127.0.0.1:26760`, Slot `0`) for emulators.
- **Power, Battery & Tray Quick-Status**: Live battery % and charging status, low-battery notifications, battery-color lightbar mode, Mic LED battery indicator, Bluetooth idle auto power-off, and multi-controller system tray status.

## Requirements
- Linux kernel `hid-playstation` / `hid-sony` / `xpad` / HID drivers (kernel >= 5.12)
- `dualsensectl` (for DualSense-specific features) and `polkit` / `pkexec` for GUI udev rule installation
- If running from source: Python 3, `PyQt6`, and `python-evdev`
- Or download the standalone **AppImage** or **Flatpak** from the [Releases](https://github.com/darkside281/HorizonControllerManager/releases) page.

## Running from Source
```bash
./run.sh
```

## Installing LED Permissions (udev)
```bash
./install_udev_rules.sh
```

## Building AppImage & Flatpak
```bash
./build_appimage.sh
./build_flatpak.sh
```
