#!/usr/bin/env bash
# ─────────────────────────────────────────────────────────────────────────────
# create_dmg.sh  —  Package the .app bundle into a distributable .dmg
# Run from the iam_pro/ directory after PyInstaller has finished:
#     bash packaging/macos/create_dmg.sh
# ─────────────────────────────────────────────────────────────────────────────
set -euo pipefail

APP_NAME="IT Access Manager Pro"
APP_BUNDLE="dist/${APP_NAME}.app"
VERSION="1.0.0"
DMG_FINAL="dist/IAMPro-${VERSION}-macOS.dmg"
DMG_TMP="dist/IAMPro_tmp.dmg"
MOUNT_DIR="/Volumes/${APP_NAME}"
STAGING="dist/dmg_staging"

# ── Sanity checks ─────────────────────────────────────────────────────────
if [ ! -d "${APP_BUNDLE}" ]; then
    echo "ERROR: ${APP_BUNDLE} not found. Run PyInstaller first."
    exit 1
fi

echo ">>> Cleaning up any previous staging / temp DMG …"
rm -rf "${STAGING}" "${DMG_TMP}" "${DMG_FINAL}"

# ── Stage contents ────────────────────────────────────────────────────────
echo ">>> Staging app bundle …"
mkdir -p "${STAGING}"
cp -R "${APP_BUNDLE}" "${STAGING}/"
ln -s /Applications "${STAGING}/Applications"

# Include user guide in the DMG root for easy access
GUIDE="packaging/IAMPro_User_Guide.pdf"
if [ -f "${GUIDE}" ]; then
    cp "${GUIDE}" "${STAGING}/IAMPro_User_Guide.pdf"
    echo ">>> User guide included in DMG."
fi

# ── Create writable DMG from staging folder ───────────────────────────────
echo ">>> Creating temporary read-write DMG …"
hdiutil create \
    -volname "${APP_NAME}" \
    -srcfolder "${STAGING}" \
    -ov \
    -format UDRW \
    "${DMG_TMP}"

# ── Mount it ──────────────────────────────────────────────────────────────
echo ">>> Mounting DMG …"
hdiutil attach "${DMG_TMP}" -mountpoint "${MOUNT_DIR}" -noautoopen -quiet

# ── Set Finder window layout via AppleScript ──────────────────────────────
echo ">>> Configuring Finder window …"
osascript <<APPLESCRIPT
tell application "Finder"
    tell disk "${APP_NAME}"
        open
        set current view of container window to icon view
        set toolbar visible of container window to false
        set statusbar visible of container window to false
        set the bounds of container window to {200, 120, 760, 440}
        set viewOptions to the icon view options of container window
        set arrangement of viewOptions to not arranged
        set icon size of viewOptions to 96
        set position of item "${APP_NAME}.app" of container window to {150, 160}
        set position of item "Applications" of container window to {410, 160}
        close
        open
        update without registering applications
        delay 2
    end tell
end tell
APPLESCRIPT

# ── Detach, convert to compressed read-only ───────────────────────────────
echo ">>> Detaching DMG …"
hdiutil detach "${MOUNT_DIR}" -quiet

echo ">>> Converting to compressed read-only DMG …"
hdiutil convert "${DMG_TMP}" \
    -format UDZO \
    -imagekey zlib-level=9 \
    -o "${DMG_FINAL}"

# ── Clean up ─────────────────────────────────────────────────────────────
rm -rf "${STAGING}" "${DMG_TMP}"

echo ""
echo "✓ Done: ${DMG_FINAL}"
echo "  Size: $(du -sh "${DMG_FINAL}" | cut -f1)"
