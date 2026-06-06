from __future__ import annotations

import re
from collections import Counter
from typing import Optional

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import (
    QColor, QKeyEvent, QMouseEvent, QSyntaxHighlighter,
    QTextCharFormat, QTextCursor, QTextDocument,
)
from PySide6.QtWidgets import QPlainTextEdit, QTextEdit

# Word-boundary keys that should insert an undo separator
_BOUNDARY_KEYS = frozenset((
    Qt.Key.Key_Space, Qt.Key.Key_Return, Qt.Key.Key_Tab,
    Qt.Key.Key_Comma, Qt.Key.Key_Period, Qt.Key.Key_Semicolon,
    Qt.Key.Key_Colon, Qt.Key.Key_Slash, Qt.Key.Key_Backslash,
))

_CODE_RE = re.compile(r"(?<![A-Za-z0-9])[A-Za-z0-9]{4}(?![A-Za-z0-9])")


class _Highlighter(QSyntaxHighlighter):
    def __init__(self, doc: QTextDocument,
                 hash_color: str, label_color: str) -> None:
        super().__init__(doc)
        self._hash_fmt  = QTextCharFormat()
        self._hash_fmt.setForeground(QColor(hash_color))
        self._label_fmt = QTextCharFormat()
        self._label_fmt.setForeground(QColor(label_color))

    def set_colors(self, hash_color: str, label_color: str) -> None:
        self._hash_fmt.setForeground(QColor(hash_color))
        self._label_fmt.setForeground(QColor(label_color))
        self.rehighlight()

    def highlightBlock(self, text: str) -> None:
        if text.startswith("#"):
            self.setFormat(0, len(text), self._hash_fmt)
        elif ":" in text:
            colon = text.index(":")
            self.setFormat(0, colon + 1, self._label_fmt)


class NotesEditor(QPlainTextEdit):
    """Rich notes editor with syntax highlighting and inline ghost-text autocomplete.

    Autocomplete priority:
      1. Label-aware  (Label: <value>  → suggests most-frequent saved value)
      2. Bigram       (previous word + current prefix)
      3. Word-frequency fallback
    Tab  → accept ghost.
    Enter→ accept ghost + insert newline.
    """

    changed = Signal()

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self._highlighter = _Highlighter(
            self.document(), "#81C784", "#FFB74D")

        self._label_cache:  dict = {}
        self._bigram_cache: dict = {}
        self._word_cache:   Counter = Counter()

        self._dup_fmt = QTextCharFormat()
        self._dup_fmt.setBackground(QColor("#BF360C"))
        self._dup_fmt.setForeground(QColor("#FFFFFF"))

        self._ghost_active = False
        self._ghost_len    = 0

        self.textChanged.connect(self._on_changed)

    def set_colors(self, hash_color: str, label_color: str,
                   dup_color: str) -> None:
        self._highlighter.set_colors(hash_color, label_color)
        self._dup_fmt.setBackground(QColor(dup_color))

    def set_autocomplete_caches(self, labels: dict, bigrams: dict,
                                 words: Counter) -> None:
        self._label_cache  = labels
        self._bigram_cache = bigrams
        self._word_cache   = words

    # ── Keystroke handling ────────────────────────────────────────────────────

    def keyPressEvent(self, event: QKeyEvent) -> None:
        key  = event.key()
        mods = event.modifiers()

        # Ctrl+Shift+U → uppercase selection
        if (mods & Qt.KeyboardModifier.ControlModifier and
                mods & Qt.KeyboardModifier.ShiftModifier and
                key == Qt.Key.Key_U):
            self._uppercase_selection()
            return

        # Tab with ghost → accept ghost, stay in field
        if key == Qt.Key.Key_Tab and self._ghost_active:
            self._accept_ghost(newline=False)
            return

        # Enter with ghost → accept ghost + newline
        if key in (Qt.Key.Key_Return, Qt.Key.Key_Enter) and self._ghost_active:
            self._accept_ghost(newline=True)
            return

        # Backspace / Escape → dismiss ghost
        if key in (Qt.Key.Key_Backspace, Qt.Key.Key_Escape) and self._ghost_active:
            self._dismiss_ghost()
            if key == Qt.Key.Key_Escape:
                return
            super().keyPressEvent(event)
            return

        # Dismiss ghost on nav keys
        if key in (Qt.Key.Key_Left, Qt.Key.Key_Right,
                   Qt.Key.Key_Up, Qt.Key.Key_Down) and self._ghost_active:
            self._dismiss_ghost()

        # Word-boundary → insert undo separator after the key
        if key in _BOUNDARY_KEYS and not self._ghost_active:
            super().keyPressEvent(event)
            self.document().clearUndoRedoStacks()   # not available; use edit_separator below
            return

        super().keyPressEvent(event)

    def _on_changed(self) -> None:
        self._highlight_dups()
        if not self._ghost_active:
            self._try_autocomplete()
        self.changed.emit()

    # ── Ghost text ────────────────────────────────────────────────────────────

    def _try_autocomplete(self) -> None:
        cur    = self.textCursor()
        line   = cur.block().text()[:cur.positionInBlock()]

        # Email guard
        if "@" in line:
            return

        remainder = self._get_completion(line)
        if not remainder:
            return

        self._ghost_active = True
        self._ghost_len    = len(remainder)

        self.blockSignals(True)
        pos = cur.position()
        cur.insertText(remainder)
        cur.setPosition(pos + len(remainder))
        cur.setPosition(pos, QTextCursor.MoveMode.KeepAnchor)
        self.setTextCursor(cur)
        self.blockSignals(False)

    def _accept_ghost(self, newline: bool) -> None:
        cur = self.textCursor()
        # Move to end of selection (end of ghost text)
        end = max(cur.anchor(), cur.position())
        cur.clearSelection()
        cur.setPosition(end)
        self.setTextCursor(cur)
        self._ghost_active = False
        self._ghost_len    = 0
        if newline:
            self.insertPlainText("\n")

    def _dismiss_ghost(self) -> None:
        if not self._ghost_active:
            return
        cur = self.textCursor()
        if cur.hasSelection():
            start = min(cur.anchor(), cur.position())
            end   = max(cur.anchor(), cur.position())
            cur.setPosition(end)
            cur.setPosition(start, QTextCursor.MoveMode.KeepAnchor)
            cur.removeSelectedText()
            cur.setPosition(start)
            self.setTextCursor(cur)
        self._ghost_active = False
        self._ghost_len    = 0

    # ── Completion engine ─────────────────────────────────────────────────────

    def _get_completion(self, line_to_cursor: str) -> Optional[str]:
        # Current word prefix
        words_in_line = re.findall(r"\b\w+\b", line_to_cursor)
        prefix = ""
        if line_to_cursor and line_to_cursor[-1].isalnum():
            prefix = words_in_line[-1] if words_in_line else ""
        if len(prefix) < 2:
            return None

        # Priority 1: label-aware
        if ":" in line_to_cursor and not line_to_cursor.startswith("#"):
            colon = line_to_cursor.index(":")
            label = line_to_cursor[:colon].strip().lower()
            typed = line_to_cursor[colon + 1:].strip()
            rem   = self._label_completion(label, typed)
            if rem:
                return rem

        # Priority 2: bigram
        if len(words_in_line) >= 2:
            prev = words_in_line[-2].lower()
            rem  = self._bigram_completion(prev, prefix)
            if rem:
                return rem

        # Priority 3: word-frequency
        return self._word_completion(prefix)

    def _label_completion(self, label: str, typed: str) -> Optional[str]:
        cache = self._label_cache.get(label)
        if not cache:
            return None
        tv = typed.lower()
        candidates = [
            (v, f) for v, f in cache.items()
            if v.lower().startswith(tv) and len(v) > len(typed)
        ]
        if not candidates:
            return None
        best = max(candidates, key=lambda x: x[1])[0]
        return best[len(typed):]

    def _bigram_completion(self, prev: str, prefix: str) -> Optional[str]:
        followers = self._bigram_cache.get(prev.lower())
        if not followers:
            return None
        p = prefix.lower()
        candidates = [
            (w, f) for w, f in followers.items()
            if w.startswith(p) and len(w) > len(prefix)
        ]
        if not candidates:
            return None
        return max(candidates, key=lambda x: x[1])[0][len(prefix):]

    def _word_completion(self, prefix: str) -> Optional[str]:
        p = prefix.lower()
        candidates = [
            (w, f) for w, f in self._word_cache.items()
            if w.startswith(p) and len(w) > len(prefix)
        ]
        if not candidates:
            return None
        return max(candidates, key=lambda x: x[1])[0][len(prefix):]

    # ── Duplicate highlight ───────────────────────────────────────────────────

    def _highlight_dups(self) -> None:
        text    = self.toPlainText()
        matches = list(_CODE_RE.finditer(text))
        self.setExtraSelections([])
        if not matches:
            return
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

    # ── Uppercase selection ───────────────────────────────────────────────────

    def _uppercase_selection(self) -> None:
        cur = self.textCursor()
        if cur.hasSelection():
            cur.insertText(cur.selectedText().upper())
