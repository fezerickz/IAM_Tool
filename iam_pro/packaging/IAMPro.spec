# -*- mode: python ; coding: utf-8 -*-
"""
PyInstaller spec for IT Access Manager Pro.
Run from the iam_pro/ directory:
    pyinstaller packaging/IAMPro.spec --clean --noconfirm
"""

import sys
from pathlib import Path

IS_WIN   = sys.platform == "win32"
IS_MAC   = sys.platform == "darwin"
ROOT     = Path(".").resolve()   # iam_pro/

# ── Optional app icons (place files here before building) ─────────────────
ICON_WIN = str(ROOT / "packaging" / "icon.ico")   if (ROOT / "packaging" / "icon.ico").exists()   else None
ICON_MAC = str(ROOT / "packaging" / "icon.icns")  if (ROOT / "packaging" / "icon.icns").exists()  else None

# ── Analysis ───────────────────────────────────────────────────────────────
GUIDE_PDF = str(ROOT / "packaging" / "IAMPro_User_Guide.pdf")

a = Analysis(
    [str(ROOT / "main.py")],
    pathex=[str(ROOT)],
    binaries=[],
    datas=[
        # Bundle the user guide so it sits next to the executable
        (GUIDE_PDF, "."),
    ],
    hiddenimports=[
        # PySide6 modules that aren't always auto-detected
        "PySide6.QtWidgets",
        "PySide6.QtCore",
        "PySide6.QtGui",
        "PySide6.QtSvg",
        "PySide6.QtSvgWidgets",
        "PySide6.QtPrintSupport",
        # App packages
        "core",
        "core.database",
        "core.models",
        "core.settings",
        "core.backup",
        "ui",
        "ui.main_window",
        "ui.sidebar",
        "ui.views.form_view",
        "ui.views.reports_view",
        "ui.views.formatter_view",
        "ui.dialogs.detail_dialog",
        "ui.dialogs.email_dialog",
        "ui.dialogs.template_manager",
        "ui.dialogs.import_dialog",
        "ui.dialogs.snippet_dialog",
        "ui.widgets.ghost_entry",
        "ui.widgets.ia_editor",
        "ui.widgets.notes_editor",
        "ui.widgets.kpi_strip",
        "ui.widgets.toast",
        "styles",
        "styles.sheet",
        "styles._tokens",
        "email_client",
        "email_client.base",
        "email_client.apple_mail",
        "email_client.outlook_win",
        # Third-party
        "rapidfuzz",
        "rapidfuzz.fuzz",
        "rapidfuzz.process",
        "sqlite3",
    ] + (["win32com", "win32com.client", "pywintypes"] if IS_WIN else []),
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[
        "tkinter", "_tkinter",
        "matplotlib", "numpy", "scipy",
        "PIL", "IPython", "jupyter",
        "test", "unittest",
    ],
    noarchive=False,
)

pyz = PYZ(a.pure)

# ── Platform builds ────────────────────────────────────────────────────────

if IS_MAC:
    exe = EXE(
        pyz, a.scripts, [],
        exclude_binaries=True,
        name="IAMPro",
        debug=False,
        strip=False,
        upx=False,
        console=False,
        icon=ICON_MAC,
        codesign_identity=None,
        entitlements_file=str(ROOT / "packaging" / "macos" / "entitlements.plist"),
    )
    coll = COLLECT(
        exe, a.binaries, a.datas,
        strip=False,
        upx=False,
        name="IAMPro",
    )
    app = BUNDLE(
        coll,
        name="IT Access Manager Pro.app",
        icon=ICON_MAC,
        bundle_identifier="com.iampro.desktop",
        version="1.0.0",
        info_plist={
            "CFBundleName":             "IT Access Manager Pro",
            "CFBundleDisplayName":      "IT Access Manager Pro",
            "CFBundleVersion":          "1.0.0",
            "CFBundleShortVersionString":"1.0.0",
            "NSPrincipalClass":         "NSApplication",
            "NSHighResolutionCapable":  True,
            "LSMinimumSystemVersion":   "11.0",
            "NSAppleEventsUsageDescription":
                "IT Access Manager Pro uses Apple Events to open Apple Mail compose windows.",
        },
    )

else:  # Windows (and fallback)
    exe = EXE(
        pyz, a.scripts, [],
        exclude_binaries=True,
        name="IAMPro",
        debug=False,
        strip=False,
        upx=False,
        console=False,
        icon=ICON_WIN,
    )
    coll = COLLECT(
        exe, a.binaries, a.datas,
        strip=False,
        upx=False,
        name="IAMPro",
    )
