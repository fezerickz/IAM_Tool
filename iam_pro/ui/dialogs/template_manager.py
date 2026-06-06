from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtGui import QFont, QTextCharFormat
from PySide6.QtWidgets import (
    QCheckBox, QColorDialog, QComboBox, QDialog, QFrame,
    QHBoxLayout, QInputDialog, QLabel, QListWidget,
    QMessageBox, QPlainTextEdit, QPushButton, QSplitter,
    QTextEdit, QVBoxLayout, QWidget,
)

from core.database import Database
from core.models import EmailTemplate, Template
from ui.widgets.ghost_entry import GhostEntry

_PLACEHOLDER_HINT = (
    "Placeholders: {full_name}  {req_num}  {app_name}  {short_id}  "
    "{emp_email}  {req_email}  {emp_num}  {role}  {req_type}  "
    "{ia_codes}  {ia_action}  {status}  {notes}  "
    "{created_date}  {due_date}  {account_info}  {userid}  "
    "{password}  {app_checklist}"
)


class TemplateManagerDialog(QDialog):
    """Manage form templates or email templates."""

    def __init__(self, db: Database, mode: str = "form",
                 parent=None) -> None:
        super().__init__(parent)
        self._db   = db
        self._mode = mode  # "form" | "email"
        title = "Form Templates" if mode == "form" else "Email Templates"
        self.setWindowTitle(title)
        self.setMinimumSize(800, 560)
        self.resize(960, 680)
        self._build_ui()
        self._reload()

    def _build_ui(self) -> None:
        lay = QHBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(0)

        # ── Left: list ────────────────────────────────────────────────────
        left = QWidget()
        left.setFixedWidth(220)
        llav = QVBoxLayout(left)
        llav.setContentsMargins(12, 16, 8, 16)
        llav.setSpacing(8)
        llav.addWidget(QLabel("Saved Items", objectName="FieldLabel"))

        self._list = QListWidget()
        self._list.currentRowChanged.connect(self._on_select)
        llav.addWidget(self._list, 1)
        lay.addWidget(left)

        sep = QFrame()
        sep.setObjectName("SectionSep")
        sep.setFrameShape(QFrame.Shape.VLine)
        lay.addWidget(sep)

        # ── Right: fields ─────────────────────────────────────────────────
        right = QWidget()
        rlay  = QVBoxLayout(right)
        rlay.setContentsMargins(16, 16, 16, 16)
        rlay.setSpacing(10)
        lay.addWidget(right, 1)

        # Name field (always present)
        rlay.addWidget(QLabel("Template Name", objectName="FieldLabel"))
        self._name_edit = GhostEntry()
        rlay.addWidget(self._name_edit)

        if self._mode == "form":
            rlay.addWidget(QLabel("App Name", objectName="FieldLabel"))
            self._app_edit = GhostEntry()
            rlay.addWidget(self._app_edit)

            splitter = QSplitter(Qt.Orientation.Vertical)

            ia_pane = QWidget()
            ia_lay  = QVBoxLayout(ia_pane)
            ia_lay.setContentsMargins(0, 0, 0, 0)
            ia_lay.addWidget(QLabel("IA Codes", objectName="FieldLabel"))
            self._ia_edit = QPlainTextEdit()
            self._ia_edit.setPlaceholderText("One code per line or comma-separated…")
            ia_lay.addWidget(self._ia_edit)
            splitter.addWidget(ia_pane)

            notes_pane = QWidget()
            notes_lay  = QVBoxLayout(notes_pane)
            notes_lay.setContentsMargins(0, 0, 0, 0)
            notes_lay.addWidget(QLabel("Notes", objectName="FieldLabel"))
            self._notes_edit = QPlainTextEdit()
            notes_lay.addWidget(self._notes_edit)
            splitter.addWidget(notes_pane)

            splitter.setStretchFactor(0, 1)
            splitter.setStretchFactor(1, 2)
            rlay.addWidget(splitter, 1)

        else:
            # ── Email mode ────────────────────────────────────────────────

            # Template type selector
            type_row = QWidget()
            trl = QHBoxLayout(type_row)
            trl.setContentsMargins(0, 0, 0, 0)
            trl.setSpacing(8)
            trl.addWidget(QLabel("Type:", objectName="FieldLabel"))
            self._type_combo = QComboBox()
            self._type_combo.addItems(["standard", "checklist"])
            self._type_combo.currentTextChanged.connect(self._on_type_changed)
            trl.addWidget(self._type_combo)
            trl.addStretch()
            rlay.addWidget(type_row)

            # Placeholder hint
            hint = QLabel(_PLACEHOLDER_HINT, objectName="FieldLabel")
            hint.setWordWrap(True)
            rlay.addWidget(hint)

            # Formatting toolbar
            rlay.addWidget(self._create_format_toolbar())

            # Rich-text body editor
            rlay.addWidget(QLabel("Email Body", objectName="FieldLabel"))
            self._body_edit = QTextEdit()
            self._body_edit.setMinimumHeight(200)
            rlay.addWidget(self._body_edit, 1)

            # Checklist items pane (shown for checklist type only)
            self._items_pane = QWidget()
            ip_lay = QVBoxLayout(self._items_pane)
            ip_lay.setContentsMargins(0, 4, 0, 0)
            ip_lay.setSpacing(4)
            ip_lay.addWidget(
                QLabel("Checklist Items (one app per line):",
                       objectName="FieldLabel"))
            self._items_edit = QPlainTextEdit()
            self._items_edit.setPlaceholderText(
                "Croesus\nFundServ\nNBIN\n…")
            self._items_edit.setMaximumHeight(120)
            ip_lay.addWidget(self._items_edit)
            self._items_pane.hide()
            rlay.addWidget(self._items_pane)

        # ── Buttons ───────────────────────────────────────────────────────
        btn_row = QWidget()
        blay = QHBoxLayout(btn_row)
        blay.setContentsMargins(0, 0, 0, 0)
        blay.setSpacing(8)

        btn_new = QPushButton("＋  New")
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
        blay.addStretch()

        btn_close = QPushButton("Close")
        btn_close.setObjectName("SecBtn")
        btn_close.clicked.connect(self.accept)
        blay.addWidget(btn_close)

        rlay.addWidget(btn_row)

    # ── Formatting toolbar (email mode only) ──────────────────────────────────

    def _create_format_toolbar(self) -> QWidget:
        toolbar = QWidget()
        tlay = QHBoxLayout(toolbar)
        tlay.setContentsMargins(0, 0, 0, 0)
        tlay.setSpacing(2)
        for label, tip, cb, style in (
            ("B",  "Bold",       self._fmt_bold,      "font-weight: bold;"),
            ("I",  "Italic",     self._fmt_italic,    "font-style: italic;"),
            ("U",  "Underline",  self._fmt_underline, "text-decoration: underline;"),
            ("A",  "Text Color", self._fmt_color,     ""),
            ("🔗", "Insert Link",self._fmt_link,      ""),
        ):
            btn = QPushButton(label)
            btn.setObjectName("CopyBtn")
            btn.setFixedSize(28, 28)
            btn.setToolTip(tip)
            btn.clicked.connect(cb)
            if style:
                btn.setStyleSheet(style)
            tlay.addWidget(btn)
        tlay.addStretch()
        return toolbar

    def _fmt_bold(self) -> None:
        fmt = QTextCharFormat()
        is_bold = (self._body_edit.currentCharFormat().fontWeight()
                   == QFont.Weight.Bold)
        fmt.setFontWeight(
            QFont.Weight.Normal if is_bold else QFont.Weight.Bold)
        self._body_edit.mergeCurrentCharFormat(fmt)

    def _fmt_italic(self) -> None:
        fmt = QTextCharFormat()
        fmt.setFontItalic(
            not self._body_edit.currentCharFormat().fontItalic())
        self._body_edit.mergeCurrentCharFormat(fmt)

    def _fmt_underline(self) -> None:
        fmt = QTextCharFormat()
        fmt.setFontUnderline(
            not self._body_edit.currentCharFormat().fontUnderline())
        self._body_edit.mergeCurrentCharFormat(fmt)

    def _fmt_color(self) -> None:
        color = QColorDialog.getColor(parent=self)
        if color.isValid():
            fmt = QTextCharFormat()
            fmt.setForeground(color)
            self._body_edit.mergeCurrentCharFormat(fmt)

    def _fmt_link(self) -> None:
        cursor   = self._body_edit.textCursor()
        selected = cursor.selectedText()
        url, ok  = QInputDialog.getText(
            self, "Insert Link", "URL:", text="https://")
        if ok and url:
            text = selected or url
            cursor.insertHtml(f'<a href="{url}">{text}</a>')

    def _on_type_changed(self, type_name: str) -> None:
        self._items_pane.setVisible(type_name == "checklist")

    # ── CRUD ──────────────────────────────────────────────────────────────────

    def _reload(self) -> None:
        self._list.clear()
        if self._mode == "form":
            for t in self._db.list_templates():
                self._list.addItem(t.name)
        else:
            for t in self._db.list_email_templates():
                self._list.addItem(t.name)

    def _on_select(self, _=None) -> None:
        item = self._list.currentItem()
        if not item:
            return
        name = item.text()
        if self._mode == "form":
            for t in self._db.list_templates():
                if t.name == name:
                    self._name_edit.setText(t.name)
                    self._app_edit.setText(t.app_name)
                    self._ia_edit.setPlainText(t.ia_codes)
                    self._notes_edit.setPlainText(t.notes)
                    break
        else:
            for t in self._db.list_email_templates():
                if t.name == name:
                    self._name_edit.setText(t.name)
                    body = t.body or ""
                    if body.strip().startswith("<"):
                        self._body_edit.setHtml(body)
                    else:
                        self._body_edit.setPlainText(body)
                    self._type_combo.setCurrentText(
                        t.template_type or "standard")
                    self._items_edit.setPlainText(t.items or "")
                    self._items_pane.setVisible(
                        (t.template_type or "standard") == "checklist")
                    break

    def _on_new(self) -> None:
        self._list.clearSelection()
        self._name_edit.clear()
        if self._mode == "form":
            self._app_edit.clear()
            self._ia_edit.clear()
            self._notes_edit.clear()
        else:
            self._body_edit.clear()
            self._type_combo.setCurrentIndex(0)
            self._items_edit.clear()
            self._items_pane.hide()
        self._name_edit.setFocus()

    def _on_save(self) -> None:
        name = self._name_edit.text().strip()
        if not name:
            QMessageBox.warning(self, "Required", "Template Name is required.")
            return
        if self._mode == "form":
            t = Template(
                name     = name,
                app_name = self._app_edit.text().strip(),
                ia_codes = self._ia_edit.toPlainText().strip(),
                notes    = self._notes_edit.toPlainText().strip(),
            )
            self._db.save_template(t)
        else:
            t = EmailTemplate(
                name          = name,
                body          = self._body_edit.toHtml(),
                template_type = self._type_combo.currentText(),
                items         = self._items_edit.toPlainText().strip(),
            )
            self._db.save_email_template(t)
        self._reload()

    def _on_delete(self) -> None:
        name = self._name_edit.text().strip()
        if not name:
            return
        if QMessageBox.question(
                self, "Delete",
                f'Delete template "{name}"?',
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
        ) != QMessageBox.StandardButton.Yes:
            return
        if self._mode == "form":
            self._db.delete_template(name)
        else:
            self._db.delete_email_template(name)
        self._on_new()
        self._reload()
