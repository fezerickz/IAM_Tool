from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QDialog, QFrame, QHBoxLayout, QLabel, QListWidget,
    QListWidgetItem, QMessageBox, QPlainTextEdit,
    QPushButton, QSplitter, QVBoxLayout, QWidget,
)

from core.database import Database
from ui.widgets.ghost_entry import GhostEntry


class SnippetDialog(QDialog):
    """Combined snippet picker and manager.

    Left panel  — list of snippet titles; click to preview, double-click to insert.
    Right panel — title + content editor for creating / editing snippets.
    Bottom bar  — Insert, New, Save, Delete, Close.

    Emits ``insert_requested(content)`` when a snippet is inserted.
    """

    insert_requested = Signal(str)

    def __init__(self, db: Database, parent=None) -> None:
        super().__init__(parent)
        self._db = db
        self.setWindowTitle("Work Notes Snippets")
        self.setMinimumSize(700, 460)
        self.resize(760, 520)
        self._build_ui()
        self._reload()

    # ──────────────────────────────────────────────────────────────────────────

    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        splitter = QSplitter(Qt.Orientation.Horizontal)
        root.addWidget(splitter, 1)

        # ── Left: snippet list ────────────────────────────────────────────
        left = QWidget()
        left.setMinimumWidth(200)
        left.setMaximumWidth(260)
        llav = QVBoxLayout(left)
        llav.setContentsMargins(12, 16, 8, 12)
        llav.setSpacing(6)
        llav.addWidget(QLabel("Snippets", objectName="FieldLabel"))

        self._list = QListWidget()
        self._list.setAlternatingRowColors(True)
        self._list.currentRowChanged.connect(self._on_select)
        self._list.itemDoubleClicked.connect(self._on_insert)
        llav.addWidget(self._list, 1)

        hint = QLabel("Double-click to insert", objectName="FieldLabel")
        hint.setAlignment(Qt.AlignmentFlag.AlignCenter)
        llav.addWidget(hint)
        splitter.addWidget(left)

        # ── Right: editor ─────────────────────────────────────────────────
        right = QWidget()
        rlay  = QVBoxLayout(right)
        rlay.setContentsMargins(12, 16, 16, 12)
        rlay.setSpacing(8)

        rlay.addWidget(QLabel("Title", objectName="FieldLabel"))
        self._title_edit = GhostEntry()
        self._title_edit.setPlaceholderText("Short descriptive title…")
        rlay.addWidget(self._title_edit)

        rlay.addWidget(QLabel("Content", objectName="FieldLabel"))
        self._content_edit = QPlainTextEdit()
        self._content_edit.setPlaceholderText(
            "Snippet text that will be inserted into Work Notes…")
        rlay.addWidget(self._content_edit, 1)

        splitter.addWidget(right)
        splitter.setStretchFactor(0, 0)
        splitter.setStretchFactor(1, 1)

        # ── Bottom buttons ────────────────────────────────────────────────
        sep = QFrame()
        sep.setObjectName("SectionSep")
        sep.setFrameShape(QFrame.Shape.HLine)
        root.addWidget(sep)

        btn_bar = QWidget()
        blay = QHBoxLayout(btn_bar)
        blay.setContentsMargins(12, 8, 12, 12)
        blay.setSpacing(8)

        self._btn_insert = QPushButton("⬆  Insert into Notes")
        self._btn_insert.setMinimumHeight(36)
        self._btn_insert.clicked.connect(self._on_insert)
        blay.addWidget(self._btn_insert)

        blay.addStretch()

        btn_new = QPushButton("＋  New")
        btn_new.setObjectName("SecBtn")
        btn_new.clicked.connect(self._on_new)
        blay.addWidget(btn_new)

        btn_save = QPushButton("💾  Save")
        btn_save.setObjectName("SuccessBtn")
        btn_save.clicked.connect(self._on_save)
        blay.addWidget(btn_save)

        btn_del = QPushButton("🗑  Delete")
        btn_del.setObjectName("DangerBtn")
        btn_del.clicked.connect(self._on_delete)
        blay.addWidget(btn_del)

        btn_close = QPushButton("Close")
        btn_close.setObjectName("SecBtn")
        btn_close.clicked.connect(self.accept)
        blay.addWidget(btn_close)

        root.addWidget(btn_bar)

    # ── Data ──────────────────────────────────────────────────────────────────

    def _reload(self) -> None:
        self._list.clear()
        for s in self._db.list_snippets():
            item = QListWidgetItem(s["title"])
            item.setData(Qt.ItemDataRole.UserRole, s)
            self._list.addItem(item)

    def _on_select(self, _=None) -> None:
        item = self._list.currentItem()
        if not item:
            return
        data = item.data(Qt.ItemDataRole.UserRole)
        self._title_edit.setText(data["title"])
        self._content_edit.setPlainText(data["content"])

    # ── Actions ───────────────────────────────────────────────────────────────

    def _on_insert(self, _=None) -> None:
        content = self._content_edit.toPlainText().strip()
        if content:
            self.insert_requested.emit(content)
            self.accept()

    def _on_new(self) -> None:
        self._list.clearSelection()
        self._title_edit.clear()
        self._content_edit.clear()
        self._title_edit.setFocus()

    def _on_save(self) -> None:
        title   = self._title_edit.text().strip()
        content = self._content_edit.toPlainText().strip()
        if not title:
            QMessageBox.warning(self, "Required", "Title is required.")
            return
        if not content:
            QMessageBox.warning(self, "Required", "Content is required.")
            return
        item = self._list.currentItem()
        sid  = (item.data(Qt.ItemDataRole.UserRole)["id"]
                if item else None)
        self._db.save_snippet(title, content, snippet_id=sid)
        self._reload()
        # Re-select the saved item
        for i in range(self._list.count()):
            if self._list.item(i).text() == title:
                self._list.setCurrentRow(i)
                break

    def _on_delete(self) -> None:
        item = self._list.currentItem()
        if not item:
            return
        title = item.text()
        if QMessageBox.question(
            self, "Delete",
            f'Delete snippet "{title}"?',
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
        ) != QMessageBox.StandardButton.Yes:
            return
        sid = item.data(Qt.ItemDataRole.UserRole)["id"]
        self._db.delete_snippet(sid)
        self._on_new()
        self._reload()
