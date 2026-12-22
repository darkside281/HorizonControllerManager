#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
APP_ID="io.github.darkside281.HorizonControllerManager"
STAGE_DIR="$SCRIPT_DIR/build/flatpak-stage"
REPO_DIR="$SCRIPT_DIR/flatpak-repo"
OUT_BUNDLE="$SCRIPT_DIR/Horizon_Controller_Manager-x86_64.flatpak"

if ! command -v flatpak-builder >/dev/null 2>&1; then
    echo "Missing 'flatpak-builder'. Install with: sudo pacman -S flatpak-builder"
    exit 1
fi

if [[ ! -d "$SCRIPT_DIR/build/AppDir/usr/bin/dualsense-studio" ]]; then
    echo "AppDir bundle not found; running build_appimage.sh first..."
    "$SCRIPT_DIR/build_appimage.sh"
fi

rm -rf "$STAGE_DIR" "$REPO_DIR"
mkdir -p "$STAGE_DIR/bundle" "$STAGE_DIR/flatpak" "$STAGE_DIR/assets"
cp -a "$SCRIPT_DIR/build/AppDir/usr/bin/dualsense-studio/." "$STAGE_DIR/bundle/"
cp -L /usr/lib/libhidapi-hidraw.so.0 "$STAGE_DIR/libhidapi-hidraw.so.0"
cp "$(command -v dualsensectl)" "$STAGE_DIR/dualsensectl"
cp "$SCRIPT_DIR/flatpak/$APP_ID.desktop" "$STAGE_DIR/flatpak/"
cp "$SCRIPT_DIR/flatpak/$APP_ID.yml" "$STAGE_DIR/flatpak/"
cp "$SCRIPT_DIR/assets/logo.svg" "$STAGE_DIR/assets/"

flatpak-builder --user --force-clean --repo="$REPO_DIR" "$SCRIPT_DIR/build/flatpak-build" "$STAGE_DIR/flatpak/$APP_ID.yml"
flatpak build-bundle "$REPO_DIR" "$OUT_BUNDLE" "$APP_ID"
echo "Built $OUT_BUNDLE"
