#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
APPDIR="$SCRIPT_DIR/build/AppDir"
OUT_IMAGE="$SCRIPT_DIR/Horizon_Controller_Manager-x86_64.AppImage"
RUNTIME_FILE="$SCRIPT_DIR/build/runtime-x86_64"

if ! command -v pyinstaller >/dev/null 2>&1; then
    echo "Missing 'pyinstaller'. Install with: yay -S pyinstaller"
    exit 1
fi

if ! command -v appimagetool >/dev/null 2>&1; then
    echo "Missing 'appimagetool'. Install with: yay -S appimagetool-bin"
    exit 1
fi

rm -rf "$APPDIR" "$SCRIPT_DIR/build/pyinstaller-work" "$SCRIPT_DIR/build/dualsense-studio.spec"
mkdir -p "$APPDIR/usr/bin"

pyinstaller \
    --noconfirm \
    --onedir \
    --windowed \
    --name dualsense-studio \
    --add-data "$SCRIPT_DIR/assets:assets" \
    --add-data "$SCRIPT_DIR/install_udev_rules.sh:." \
    --distpath "$APPDIR/usr/bin" \
    --workpath "$SCRIPT_DIR/build/pyinstaller-work" \
    --specpath "$SCRIPT_DIR/build" \
    "$SCRIPT_DIR/main.py"

cat > "$APPDIR/AppRun" <<'EOF'
#!/usr/bin/env bash
HERE="$(dirname "$(readlink -f "$0")")"
exec "$HERE/usr/bin/dualsense-studio/dualsense-studio" "$@"
EOF
chmod +x "$APPDIR/AppRun"

cp "$SCRIPT_DIR/assets/logo.svg" "$APPDIR/dualsense-studio.svg"
QT_QPA_PLATFORM=offscreen python3 -c "
import sys
from PyQt6.QtWidgets import QApplication
from PyQt6.QtGui import QIcon
app = QApplication(sys.argv)
QIcon('$SCRIPT_DIR/assets/logo.svg').pixmap(256, 256).save('$APPDIR/dualsense-studio.png')
"

cat > "$APPDIR/dualsense-studio.desktop" <<'EOF'
[Desktop Entry]
Type=Application
Name=Horizon Controller Manager
Comment=Configure and test PS5 DualSense controller on Linux
Exec=dualsense-studio
Icon=dualsense-studio
Terminal=false
Categories=Utility;HardwareSettings;
EOF

UPDATE_INFO="gh-releases-zsync|darkside281|HorizonControllerManager|latest|Horizon_Controller_Manager-*x86_64.AppImage.zsync"
if [[ -f "$RUNTIME_FILE" ]]; then
    ARCH=x86_64 appimagetool -u "$UPDATE_INFO" --runtime-file "$RUNTIME_FILE" "$APPDIR" "$OUT_IMAGE"
else
    ARCH=x86_64 appimagetool -u "$UPDATE_INFO" "$APPDIR" "$OUT_IMAGE"
fi
echo "Built $OUT_IMAGE (with embedded Gear Lever / zsync update info)"
