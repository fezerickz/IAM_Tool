from __future__ import annotations

import re

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import (
    QColor, QKeyEvent, QMouseEvent, QTextCharFormat, QTextCursor,
)
from PySide6.QtWidgets import QPlainTextEdit, QTextEdit

# Exactly 4-char alphanumeric code, not adjacent to other alnum chars
_CODE_RE = re.compile(r"(?<![A-Za-z0-9])[A-Za-z0-9]{4}(?![A-Za-z0-9])")


class IaEditor(QPlainTextEdit):
    """IA Codes text editor.

    Features:
    - Auto-uppercase every character as typed
    - Asterisk-wrapped content: *ABCD* collapses spaces inside asterisks
    - Duplicate 4-char code highlight (orange background)
    - Smart reformatter: wrap content in ,…, or  … , press Enter/Tab to join
    - Ctrl+Z / Ctrl+Y undo-redo (native QPlainTextEdit)
    - Ctrl+Shift+U  uppercase selection
    """

    changed = Signal()

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self._dup_color  = QColor("#BF360C")
        self._dup_fmt    = QTextCharFormat()
        self._dup_fmt.setBackground(self._dup_color)
        self._dup_fmt.setForeground(QColor("#FFFFFF"))
        self.textChanged.connect(self._on_text_changed)

    def set_dup_color(self, hex_color: str) -> None:
        self._dup_color = QColor(hex_color)
        self._dup_fmt.setBackground(self._dup_color)

    # ── Keystroke handling ────────────────────────────────────────────────────

    def keyPressEvent(self, event: QKeyEvent) -> None:
        key   = event.key()
        mods  = event.modifiers()

        # Ctrl+Shift+U → uppercase selection
        if (mods & Qt.KeyboardModifier.ControlModifier and
                mods & Qt.KeyboardModifier.ShiftModifier and
                key == Qt.Key.Key_U):
            self._uppercase_selection()
            return

        # Enter / Tab → smart reformatter
        if key in (Qt.Key.Key_Return, Qt.Key.Key_Enter, Qt.Key.Key_Tab):
            if self._try_reformat():
                return

        super().keyPressEvent(event)

    # ── Auto-uppercase ────────────────────────────────────────────────────────

    def _on_text_changed(self) -> None:
        self._apply_caps()
        self._highlight_dups()
        self.changed.emit()

    def _apply_caps(self) -> None:
        cur     = self.textCursor()
        pos     = cur.position()
        raw     = self.toPlainText()
        cleaned = re.sub(r"\*([^*]+)\*",
                         lambda m: f"*{m.group(1).replace(' ', '')}*", raw)
        upped   = cleaned.upper()
        if upped == raw:
            return
        self.blockSignals(True)
        self.setPlainText(upped)
        cur2 = self.textCursor()
        cur2.setPosition(min(pos, len(upped)))
        self.setTextCursor(cur2)
        self.blockSignals(False)

    # ── Duplicate highlight ───────────────────────────────────────────────────

    def _highlight_dups(self) -> None:
        text    = self.toPlainText()
        matches = list(_CODE_RE.finditer(text))

        # Clear existing extra selections
        self.setExtraSelections([])
        if not matches:
            return

        from collections import Counter
        counts = Counter(m.group(0).upper() for m in matches)
        sels   = []
        for m in matches:
            if counts[m.group(0).upper()] > 1:
                sel = QTextEdit.ExtraSelection()
                cur = self.textCursor()
                cur.setPosition(m.start())
                cur.setPosition(m.end(), QTextCursor.MoveMode.KeepAnchor)
                sel.cursor = cur
                sel.format  = self._dup_fmt
                sels.append(sel)
        self.setExtraSelections(sels)

    # ── Double-click: select whitespace run between words ─────────────────────

    def mouseDoubleClickEvent(self, event: QMouseEvent) -> None:
        cursor = self.cursorForPosition(event.position().toPoint())
        doc    = self.document()
        pos    = cursor.position()
        if pos < doc.characterCount() and doc.characterAt(pos) in (' ', '\t'):
            start, end = pos, pos
            while start > 0 and doc.characterAt(start - 1) in (' ', '\t'):
                start -= 1
            while end < doc.characterCount() - 1 and doc.characterAt(end) in (' ', '\t'):
                end += 1
            cursor.setPosition(start)
            cursor.setPosition(end, QTextCursor.MoveMode.KeepAnchor)
            self.setTextCursor(cursor)
            return
        super().mouseDoubleClickEvent(event)

    # ── Smart reformatter ─────────────────────────────────────────────────────

    def _try_reformat(self) -> bool:
        content = self.toPlainText()
        sep = None
        if content.startswith(",") and content.endswith(","):
            sep = ","
        elif content.startswith(" ") and content.endswith(" "):
            sep = " "
        if sep is None:
            return False

        all_tokens = re.findall(
            r"(?<![A-Za-z0-9])[A-Za-z0-9]+(?![A-Za-z0-9])", content)
        valid   = [t for t in all_tokens if len(t) == 4]
        skipped = [t for t in all_tokens if len(t) != 4]
        if len(valid) <= 1:
            return False

        self.setPlainText(sep.join(valid))
        cur = self.textCursor()
        cur.movePosition(QTextCursor.MoveOperation.End)
        self.setTextCursor(cur)
        return True

    # ── Uppercase selection ───────────────────────────────────────────────────

    def _uppercase_selection(self) -> None:
        cur = self.textCursor()
        if not cur.hasSelection():
            return
        selected = cur.selectedText().upper()
        cur.insertText(selected)
