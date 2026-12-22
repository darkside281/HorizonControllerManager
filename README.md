# Horizon Controller Manager

A native Linux PyQt6 desktop app for managing, testing, and configuring Sony PS5 DualSense controllers.

## Features
- **Live Input & Motion Tester**: Real-time button, D-pad, analog stick (with drift % and circularity trace), L2/R2 trigger, 2-finger touchpad, accelerometer tilt, and gyroscope visualization.
- **Lights & Colors**: Custom RGB picker, presets, **Horizon Logo Color Scheme** animated cycle, brightness control, Player LEDs, and Mic LED control.
- **Triggers & Haptics**: Adaptive trigger effects (`feedback`, `weapon`, `bow`, `vibration`, `off`), Left / Right / Both rumble testing, and motor attenuation (`0–7`).
- **Audio & Mic**: Speaker output switching (`internal`, `headphone`, `both`), speaker/mic volume, and mic mute.
- **Power & Battery**: Live battery % and charging status, low-battery notifications, battery-color lightbar mode, Mic LED battery indicator (flashes when low, solid when charging/full), and configurable Bluetooth idle auto power-off (15 min default).
- **CemuHook / DSU Motion Server**: Built-in UDP motion server (`127.0.0.1:26760`, Slot `0`) for emulators.
- **Profiles, System Tray & Autostart**: Save/apply profiles, monochrome/custom tray icons, XDG autostart (`--minimized`), and distro dependency checker.

## Requirements
- Linux kernel `hid-playstation` driver (kernel >= 5.12)
- `dualsensectl` (and `polkit` / `pkexec` for GUI udev rule installation)
- If running from source: Python 3, `PyQt6`, and `python-evdev`
- Or download the standalone **AppImage** from the [Releases](https://github.com/darkside281/HorizonControllerManager/releases) page.

## Running from Source
```bash
./run.sh
```

## Installing LED Permissions (udev)
```bash
./install_udev_rules.sh
```

## Building the AppImage
```bash
./build_appimage.sh
```
