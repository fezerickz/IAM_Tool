from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Any

logger = logging.getLogger("iam.settings")


class Settings:
    _DEFAULTS: dict[str, Any] = {
        "theme":            "dark",
        "geometry":         "1100x820",
        "window_pos":       None,
        "active_view":      "form",
        "sidebar_expanded": False,
        "email_from":       "",
        "last_import_path": "",
    }

    def __init__(self, path: str) -> None:
        self._path = Path(path)
        self._data: dict[str, Any] = dict(self._DEFAULTS)
        self._load()

    def _load(self) -> None:
        if not self._path.exists():
            return
        try:
            with open(self._path, "r", encoding="utf-8") as f:
                stored = json.load(f)
            for key, default in self._DEFAULTS.items():
                if key in stored:
                    self._data[key] = stored[key]
        except (json.JSONDecodeError, OSError) as e:
            logger.warning("Settings load error (%s): %s — using defaults", self._path, e)

    def save(self) -> None:
        try:
            with open(self._path, "w", encoding="utf-8") as f:
                json.dump(self._data, f, indent=2)
        except OSError as e:
            logger.warning("Settings save error: %s", e)

    def get(self, key: str, fallback: Any = None) -> Any:
        return self._data.get(key, fallback)

    def set(self, key: str, value: Any) -> None:
        self._data[key] = value

    # Typed shortcuts
    @property
    def theme(self) -> str:
        return self._data.get("theme", "dark")

    @theme.setter
    def theme(self, v: str) -> None:
        self._data["theme"] = v

    @property
    def geometry(self) -> str:
        return self._data.get("geometry", "1100x820")

    @geometry.setter
    def geometry(self, v: str) -> None:
        self._data["geometry"] = v

    @property
    def window_pos(self):
        return self._data.get("window_pos")

    @window_pos.setter
    def window_pos(self, v) -> None:
        self._data["window_pos"] = v

    @property
    def active_view(self) -> str:
        return self._data.get("active_view", "form")

    @active_view.setter
    def active_view(self, v: str) -> None:
        self._data["active_view"] = v

    @property
    def sidebar_expanded(self) -> bool:
        return self._data.get("sidebar_expanded", False)

    @sidebar_expanded.setter
    def sidebar_expanded(self, v: bool) -> None:
        self._data["sidebar_expanded"] = v

    @property
    def email_from(self) -> str:
        return self._data.get("email_from", "")

    @email_from.setter
    def email_from(self, v: str) -> None:
        self._data["email_from"] = v
