"""IT Access Manager Pro — entry point."""
from __future__ import annotations

import logging
import os
import sys
from pathlib import Path
from logging.handlers import RotatingFileHandler

# ── Data directory (platform-aware) ───────────────────────────────────────────

def _data_dir() -> Path:
    if os.name == "nt":
        base = os.environ.get("LOCALAPPDATA") or Path.home() / "AppData" / "Local"
    else:
        base = os.environ.get("XDG_DATA_HOME") or Path.home() / ".local" / "share"
    d = Path(base) / "IAMPro"
    d.mkdir(parents=True, exist_ok=True)
    return d


DATA_DIR      = _data_dir()
DB_FILE       = str(DATA_DIR / "requests_db.sqlite")
SETTINGS_FILE = str(DATA_DIR / "settings.json")
LOG_FILE      = DATA_DIR / "iam.log"

# ── Logging ───────────────────────────────────────────────────────────────────

def _setup_logging() -> None:
    root = logging.getLogger("iam")
    if root.handlers:
        return
    root.setLevel(logging.INFO)
    fmt = logging.Formatter(
        "%(asctime)s | %(levelname)-7s | %(name)s | %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )
    try:
        fh = RotatingFileHandler(
            LOG_FILE, maxBytes=5_000_000, backupCount=3, encoding="utf-8")
        fh.setFormatter(fmt)
        root.addHandler(fh)
    except OSError as e:
        sys.stderr.write(f"[iam] Cannot open log file: {e}\n")
    ch = logging.StreamHandler()
    ch.setLevel(logging.WARNING)
    ch.setFormatter(fmt)
    root.addHandler(ch)


# ── Bootstrap ─────────────────────────────────────────────────────────────────

def main() -> None:
    _setup_logging()
    logger = logging.getLogger("iam.main")
    logger.info("Starting IAM Pro — data dir: %s", DATA_DIR)

    # Run daily backup BEFORE opening the DB
    from core.backup import rotate as backup_rotate
    backup_rotate(DB_FILE, str(DATA_DIR))

    from PySide6.QtWidgets import QApplication
    from PySide6.QtCore import Qt
    from PySide6.QtGui import QFont

    # Add project root to sys.path so relative imports work when frozen
    if getattr(sys, "frozen", False):
        sys.path.insert(0, sys._MEIPASS)  # type: ignore[attr-defined]

    app = QApplication(sys.argv)
    app.setApplicationName("IT Access Manager Pro")
    app.setOrganizationName("IAMPro")

    # Let Qt pick the system font on each platform (SF Pro on macOS, Segoe UI on Windows).
    # Setting no family avoids the "missing font family" alias-lookup penalty.
    if sys.platform == "darwin":
        font = QFont()           # Qt resolves to SF Pro / .AppleSystemUIFont
        font.setPointSize(13)
    else:
        font = QFont("Segoe UI", 10)
    app.setFont(font)

    # High-DPI
    app.setAttribute(Qt.ApplicationAttribute.AA_UseHighDpiPixmaps, True)

    # Core objects
    from core.database import Database
    from core.settings import Settings

    settings = Settings(SETTINGS_FILE)
    db       = Database(DB_FILE)

    # Build and show main window
    from ui.main_window import MainWindow
    window = MainWindow(db, settings)
    window.show()

    sys.exit(app.exec())


if __name__ == "__main__":
    main()
