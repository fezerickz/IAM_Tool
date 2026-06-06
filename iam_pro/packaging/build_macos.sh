#!/usr/bin/env bash
# ─────────────────────────────────────────────────────────────────────────────
# build_macos.sh  —  Full macOS build: venv → PyInstaller → .app → .dmg
# Run from anywhere; the script cd's to iam_pro/ automatically.
#
#   bash packaging/build_macos.sh
#
# Output: dist/IAMPro-1.0.0-macOS.dmg
# ─────────────────────────────────────────────────────────────────────────────
set -euo pipefail
cd "$(dirname "$0")/.."    # always run from iam_pro/

VENV=".venv_build"

echo "══════════════════════════════════════════════"
echo "  IT Access Manager Pro  —  macOS Build"
echo "══════════════════════════════════════════════"

# ── 1. Virtual environment ────────────────────────────────────────────────
if [ ! -d "${VENV}" ]; then
    echo ">>> Creating build venv …"
    python3 -m venv "${VENV}"
fi
source "${VENV}/bin/activate"

# ── 2. Dependencies ───────────────────────────────────────────────────────
echo ">>> Installing app dependencies …"
pip install --quiet --upgrade pip
pip install --quiet -r requirements.txt

echo ">>> Installing PyInstaller …"
pip install --quiet "pyinstaller>=6.0" "pyinstaller-hooks-contrib>=2024.0"

# ── 3. Clean previous build ───────────────────────────────────────────────
echo ">>> Cleaning previous build artefacts …"
rm -rf build dist

# ── 4. PyInstaller ────────────────────────────────────────────────────────
echo ">>> Generating user guide PDF …"
python3 packaging/generate_guide.py

echo ">>> Running PyInstaller …"
pyinstaller packaging/IAMPro.spec --clean --noconfirm

echo ">>> .app bundle created at: dist/IT Access Manager Pro.app"

# ── 5. DMG ────────────────────────────────────────────────────────────────
echo ">>> Creating .dmg …"
bash packaging/macos/create_dmg.sh

deactivate
echo ""
echo "✓ Build complete."
echo "  Installer: dist/IAMPro-1.0.0-macOS.dmg"
