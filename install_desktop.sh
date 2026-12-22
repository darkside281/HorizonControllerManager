#!/usr/bin/env bash
set -euo pipefail
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
APP_DIR="$HOME/.local/share/applications"
mkdir -p "$APP_DIR"

cat > "$APP_DIR/dualsense-studio.desktop" <<EOF
[Desktop Entry]
Type=Application
Name=Horizon Controller Manager
Comment=Configure and test PS5 DualSense controller on Linux
Exec=$SCRIPT_DIR/run.sh
Icon=$SCRIPT_DIR/assets/logo.svg
Terminal=false
Categories=Utility;Settings;HardwareSettings;
Keywords=PS5;DualSense;Controller;Gamepad;Battery;
EOF

echo "Installed $APP_DIR/dualsense-studio.desktop"
