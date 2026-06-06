from __future__ import annotations

import logging
import shutil
from datetime import datetime
from pathlib import Path

logger = logging.getLogger("iam.backup")

KEEP = 7


def rotate(db_path: str, data_dir: str) -> None:
    """Create one daily backup of *db_path* inside *data_dir* and purge old ones."""
    src = Path(db_path)
    if not src.exists():
        return
    data = Path(data_dir)
    today  = datetime.now().strftime("%Y%m%d")
    target = data / f"requests_{today}.bak.sqlite"
    if not target.exists():
        try:
            shutil.copy2(src, target)
            logger.info("Daily backup created: %s", target.name)
        except OSError as e:
            logger.warning("Backup creation failed: %s", e)
            return

    backups = sorted(data.glob("requests_*.bak.sqlite"))
    for old in backups[:-KEEP]:
        try:
            old.unlink()
            logger.info("Purged old backup: %s", old.name)
        except OSError as e:
            logger.warning("Could not purge %s: %s", old.name, e)
