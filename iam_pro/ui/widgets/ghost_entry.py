from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QKeyEvent
from PySide6.QtWidgets import QLineEdit


class GhostEntry(QLineEdit):
    """QLineEdit with inline ghost-text autocomplete.

    Suggestions appear as selected text after the cursor.
    Tab  → accept suggestion (keep text, clear selection, stay in field).
    Enter→ accept suggestion + emit ``accepted`` (caller moves focus).
    Backspace/Delete with selection → clear ghost, revert to typed prefix.
    """

    accepted = Signal()  # emitted when Enter accepts a suggestion

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self._cache: list[str] = []
        self._typed: str = ""
        self.textEdited.connect(self._on_edited)

    def set_cache(self, items: list[str]) -> None:
        self._cache = items

    def _on_edited(self, text: str) -> None:
        self._typed = text
        self._suggest(text)

    def _suggest(self, prefix: str) -> None:
        if not prefix:
            return
        lower = prefix.lower()
        for item in self._cache:
            if item.lower().startswith(lower) and len(item) > len(prefix):
                remainder = item[len(prefix):]
                # Block signals so textEdited doesn't re-fire
                self.blockSignals(True)
                self.setText(prefix + remainder)
                self.setSelection(len(prefix), len(remainder))
                self.blockSignals(False)
                return

    def keyPressEvent(self, event: QKeyEvent) -> None:
        key = event.key()
        has_sel = self.hasSelectedText()

        if key == Qt.Key.Key_Tab and has_sel:
            # Accept ghost: move cursor to end, clear selection
            end = len(self.text())
            self.setSelection(end, 0)
            self.setCursorPosition(end)
            self._typed = self.text()
            event.accept()
            return

        if key in (Qt.Key.Key_Return, Qt.Key.Key_Enter) and has_sel:
            end = len(self.text())
            self.setSelection(end, 0)
            self.setCursorPosition(end)
            self._typed = self.text()
            self.accepted.emit()
            event.accept()
            return

        if key in (Qt.Key.Key_Backspace, Qt.Key.Key_Delete) and has_sel:
            # Clear the ghost, keep only what the user typed
            self.blockSignals(True)
            self.setText(self._typed)
            self.setCursorPosition(len(self._typed))
            self.blockSignals(False)
            event.accept()
            return

        if key == Qt.Key.Key_Escape and has_sel:
            self.blockSignals(True)
            self.setText(self._typed)
            self.setCursorPosition(len(self._typed))
            self.blockSignals(False)
            event.accept()
            return

        super().keyPressEvent(event)
