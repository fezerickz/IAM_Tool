from __future__ import annotations

import re
import sys
from typing import Optional

from PySide6.QtCore import Qt
from PySide6.QtGui import QFont, QTextCharFormat
from PySide6.QtWidgets import (
    QCheckBox, QColorDialog, QDialog, QFrame, QHBoxLayout,
    QInputDialog, QLabel, QLineEdit, QMessageBox, QPushButton,
    QScrollArea, QTextEdit, QVBoxLayout, QWidget,
)

from core.database import Database
from core.models import EmailTemplate, Request
from ui.widgets.ghost_entry import GhostEntry


def _substitute(text: str, data: dict) -> str:
    """Replace {key} placeholders; unknown keys are left unchanged."""
    def repl(m: re.Match) -> str:
        return str(data.get(m.group(1), m.group(0)))
    return re.sub(r'\{(\w+)\}', repl, text)


def _prepare_html_for_email(html: str) -> str:
    """Strip Qt's internal <style> block and return body-only HTML.

    Qt's toHtml() wraps content in a full document with a <head> containing
    internal CSS rules (pre-wrap, marker pseudo-elements, etc.) that mail
    clients render as visible text or ignore, breaking rich-text formatting.
    Extracting just the <body> inner HTML preserves all inline style= attrs
    (which carry bold, colour, etc.) while removing the problematic head.
    """
    m = re.search(r'<body([^>]*)>(.*?)</body>', html, re.DOTALL | re.IGNORECASE)
    if not m:
        # Fragment or plain text — strip any stray <style> blocks
        return re.sub(
            r'<style[^>]*>.*?</style>', '', html,
            flags=re.DOTALL | re.IGNORECASE,
        ).strip()
    body_attrs = m.group(1)
    body_inner = m.group(2).strip()
    style_m = re.search(r'style="([^"]*)"', body_attrs, re.IGNORECASE)
    if style_m:
        return f'<div style="{style_m.group(1)}">{body_inner}</div>'
    return body_inner


class EmailDialog(QDialog):
    """In-app email compose dialog with WYSIWYG rich-text body.

    Supports:
    - Rich-text formatting (bold, italic, underline, colour, hyperlinks)
    - Checklist mode  — shows QCheckBoxes when template_type == 'checklist'
    - {password} mode — shows a secure input field when the placeholder is
                        present in the template body (substituted at send time)
    - employee_only   — disables CC field (used for the password email leg)
    - template        — pre-select a specific EmailTemplate on open
    """

    def __init__(
        self,
        req: Request,
        db: Database,
        default_from: str = "",
        template: Optional[EmailTemplate] = None,
        employee_only: bool = False,
        parent=None,
    ) -> None:
        super().__init__(parent)
        self._req           = req
        self._db            = db
        self._preset_tmpl   = template
        self._employee_only = employee_only
        self._checklist_cbs: list[QCheckBox] = []
        self.setWindowTitle("Compose Email")
        self.setMinimumSize(720, 620)
        self.resize(780, 700)
        self._build_ui(default_from)
        self._load_initial_template()

    # ── UI construction ───────────────────────────────────────────────────────

    def _build_ui(self, default_from: str) -> None:
        lay = QVBoxLayout(self)
        lay.setContentsMargins(20, 20, 20, 16)
        lay.setSpacing(8)

        def field_row(label: str, widget: QWidget) -> None:
            r = QWidget()
            rl = QHBoxLayout(r)
            rl.setContentsMargins(0, 0, 0, 0)
            rl.setSpacing(8)
            lbl = QLabel(label)
            lbl.setObjectName("FieldLabel")
            lbl.setFixedWidth(70)
            rl.addWidget(lbl)
            rl.addWidget(widget, 1)
            lay.addWidget(r)

        # From
        self._from_edit = GhostEntry()
        self._from_edit.setText(default_from)
        self._from_edit.setPlaceholderText("sender@example.com or group mailbox")
        field_row("From:", self._from_edit)

        # To
        self._to_edit = GhostEntry()
        self._to_edit.setText(self._req.emp_email)
        field_row("To:", self._to_edit)

        # CC — disabled in employee_only mode (password email must not go to requestor)
        self._cc_edit = GhostEntry()
        if self._employee_only:
            self._cc_edit.setEnabled(False)
            self._cc_edit.setPlaceholderText("(not sent — password email)")
        else:
            self._cc_edit.setText(self._req.req_email)
        field_row("CC:", self._cc_edit)

        # Subject
        self._subj_edit = GhostEntry()
        self._subj_edit.setText(
            f"{self._req.req_num} - {self._req.app_name}".strip(" -"))
        field_row("Subject:", self._subj_edit)

        # Template selector
        tmpl_row = QWidget()
        trl = QHBoxLayout(tmpl_row)
        trl.setContentsMargins(0, 0, 0, 0)
        trl.setSpacing(8)
        lbl_t = QLabel("Template:")
        lbl_t.setObjectName("FieldLabel")
        lbl_t.setFixedWidth(70)
        trl.addWidget(lbl_t)
        from PySide6.QtWidgets import QComboBox
        self._tmpl_combo = QComboBox()
        self._tmpl_combo.addItem("— select template —")
        for t in self._db.list_email_templates():
            self._tmpl_combo.addItem(t.name)
        self._tmpl_combo.activated.connect(self._on_template_selected)
        trl.addWidget(self._tmpl_combo, 1)
        lay.addWidget(tmpl_row)

        # ── Checklist panel (hidden until a checklist template is loaded) ──
        self._checklist_frame = QFrame()
        self._checklist_frame.setFrameShape(QFrame.Shape.StyledPanel)
        cf_outer = QVBoxLayout(self._checklist_frame)
        cf_outer.setContentsMargins(8, 6, 8, 6)
        cf_outer.setSpacing(4)
        cf_outer.addWidget(QLabel("Select updated applications:",
                                  objectName="FieldLabel"))
        # Scrollable area for checkboxes
        self._cl_scroll = QScrollArea()
        self._cl_scroll.setWidgetResizable(True)
        self._cl_scroll.setFrameShape(QFrame.Shape.NoFrame)
        self._cl_scroll.setMinimumHeight(120)
        self._cl_scroll.setMaximumHeight(300)
        self._cl_inner = QWidget()
        self._cl_layout = QVBoxLayout(self._cl_inner)
        self._cl_layout.setContentsMargins(0, 0, 0, 0)
        self._cl_layout.setSpacing(2)
        self._cl_layout.addStretch()
        self._cl_scroll.setWidget(self._cl_inner)
        cf_outer.addWidget(self._cl_scroll)
        self._checklist_frame.hide()
        lay.addWidget(self._checklist_frame)

        # ── Body label + formatting toolbar ───────────────────────────────
        body_hdr = QWidget()
        bh_lay = QHBoxLayout(body_hdr)
        bh_lay.setContentsMargins(0, 0, 0, 0)
        bh_lay.setSpacing(6)
        bh_lay.addWidget(QLabel("Body:", objectName="FieldLabel"))
        bh_lay.addStretch()
        for label, tip, cb in (
            ("B",  "Bold",      self._fmt_bold),
            ("I",  "Italic",    self._fmt_italic),
            ("U",  "Underline", self._fmt_underline),
            ("A",  "Text Color",self._fmt_color),
            ("🔗", "Insert Link",self._fmt_link),
        ):
            btn = QPushButton(label)
            btn.setObjectName("CopyBtn")
            btn.setFixedSize(28, 28)
            btn.setToolTip(tip)
            btn.clicked.connect(cb)
            if label == "B":
                btn.setStyleSheet("font-weight: bold;")
            elif label == "I":
                btn.setStyleSheet("font-style: italic;")
            elif label == "U":
                btn.setStyleSheet("text-decoration: underline;")
            bh_lay.addWidget(btn)
        lay.addWidget(body_hdr)

        # ── Rich-text body editor ──────────────────────────────────────────
        self._body_edit = QTextEdit()
        self._body_edit.setMinimumHeight(260)
        lay.addWidget(self._body_edit, 1)

        # ── Password field (hidden until {password} is in the template) ───
        self._pwd_row = QWidget()
        pwd_lay = QHBoxLayout(self._pwd_row)
        pwd_lay.setContentsMargins(0, 0, 0, 0)
        pwd_lay.setSpacing(8)
        pwd_lbl = QLabel("Password:")
        pwd_lbl.setObjectName("FieldLabel")
        pwd_lbl.setFixedWidth(70)
        pwd_lay.addWidget(pwd_lbl)
        self._pwd_edit = QLineEdit()
        self._pwd_edit.setEchoMode(QLineEdit.EchoMode.Password)
        self._pwd_edit.setPlaceholderText("Enter temporary password (not stored)")
        pwd_lay.addWidget(self._pwd_edit, 1)
        btn_toggle = QPushButton("👁")
        btn_toggle.setObjectName("CopyBtn")
        btn_toggle.setFixedSize(28, 28)
        btn_toggle.setToolTip("Show / hide password")
        btn_toggle.setCheckable(True)
        btn_toggle.toggled.connect(
            lambda on: self._pwd_edit.setEchoMode(
                QLineEdit.EchoMode.Normal if on else QLineEdit.EchoMode.Password))
        pwd_lay.addWidget(btn_toggle)
        self._pwd_row.hide()
        lay.addWidget(self._pwd_row)

        # ── Buttons ────────────────────────────────────────────────────────
        btn_row = QWidget()
        brl = QHBoxLayout(btn_row)
        brl.setContentsMargins(0, 0, 0, 0)
        brl.setSpacing(8)
        brl.addStretch()
        btn_send = QPushButton("✉  Send")
        btn_send.setMinimumHeight(38)
        btn_send.clicked.connect(self._on_send)
        brl.addWidget(btn_send)
        btn_cancel = QPushButton("Cancel")
        btn_cancel.setObjectName("SecBtn")
        btn_cancel.setMinimumHeight(38)
        btn_cancel.clicked.connect(self.reject)
        brl.addWidget(btn_cancel)
        lay.addWidget(btn_row)

    # ── Template loading ──────────────────────────────────────────────────────

    def _load_initial_template(self) -> None:
        templates = self._db.list_email_templates()
        by_name   = {t.name: t for t in templates}

        if self._preset_tmpl:
            t = by_name.get(self._preset_tmpl.name, self._preset_tmpl)
            idx = self._tmpl_combo.findText(t.name)
            if idx >= 0:
                self._tmpl_combo.setCurrentIndex(idx)
            self._fill_body(t)
            return

        if len(templates) == 1:
            self._tmpl_combo.setCurrentIndex(1)
            self._fill_body(templates[0])
            return

        # Auto-select checklist template when app name starts with "Update IA code"
        if self._req.app_name.lower().startswith("update ia code"):
            for t in templates:
                if t.template_type == "checklist":
                    idx = self._tmpl_combo.findText(t.name)
                    if idx >= 0:
                        self._tmpl_combo.setCurrentIndex(idx)
                    self._fill_body(t)
                    return

    def _on_template_selected(self, idx: int) -> None:
        if idx <= 0:
            return
        name = self._tmpl_combo.currentText()
        for t in self._db.list_email_templates():
            if t.name == name:
                self._fill_body(t)
                break

    def _fill_body(self, tmpl: EmailTemplate) -> None:
        req   = self._req
        notes = req.notes or ""

        # Parse structured values from notes
        account_info = ""
        userid       = ""
        for line in notes.splitlines():
            s = line.strip()
            if s.startswith("Account:") and not account_info:
                account_info = s[len("Account:"):].strip()
            elif s.startswith("UserID:") and not userid:
                userid = s[len("UserID:"):].strip()

        created_date = (req.created_at.strftime("%Y-%m-%d")
                        if req.created_at else "")
        due_date_str = (req.due_date.strftime("%Y-%m-%d")
                        if req.due_date else "")

        data = {
            "full_name":    req.full_name    or "",
            "req_num":      req.req_num      or "",
            "app_name":     req.app_name     or "",
            "short_id":     req.short_id     or "",
            "emp_email":    req.emp_email    or "",
            "req_email":    req.req_email    or "",
            "emp_num":      req.emp_num      or "",
            "role":         req.role         or "",
            "req_type":     req.req_type     or "",
            "ia_action":    req.ia_action    or "",
            "ia_codes":     req.ia_codes     or "",
            "notes":        req.notes        or "",
            "status":       req.status       or "",
            "created_date": created_date,
            "due_date":     due_date_str,
            "account_info": account_info,
            "userid":       userid,
            # {password} and {app_checklist} are intentionally left
            # unsubstituted here — they are resolved at send time.
        }

        body = _substitute(tmpl.body, data)

        if body.strip().startswith("<"):
            self._body_edit.setHtml(body)
        else:
            self._body_edit.setPlainText(body)

        # Show password field if the placeholder is present
        self._pwd_row.setVisible("{password}" in tmpl.body)

        # Show / populate checklist panel
        is_checklist = tmpl.template_type == "checklist"
        self._checklist_frame.setVisible(is_checklist)
        if is_checklist:
            self._populate_checklist(tmpl.items)

    # ── Checklist helpers ─────────────────────────────────────────────────────

    def _populate_checklist(self, items: str) -> None:
        for cb in self._checklist_cbs:
            cb.deleteLater()
        self._checklist_cbs.clear()
        # Remove all but the trailing stretch
        while self._cl_layout.count() > 1:
            item = self._cl_layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
        for name in items.splitlines():
            name = name.strip()
            if name:
                cb = QCheckBox(name)
                self._checklist_cbs.append(cb)
                self._cl_layout.insertWidget(
                    self._cl_layout.count() - 1, cb)

    def _build_checklist_html(self) -> str:
        lines = [
            f"{'☑' if cb.isChecked() else '☐'} {cb.text()}"
            for cb in self._checklist_cbs
        ]
        return "<br>".join(lines) if lines else ""

    # ── Formatting actions ────────────────────────────────────────────────────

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

    # ── Send ──────────────────────────────────────────────────────────────────

    def _on_send(self) -> None:
        from_addr = self._from_edit.text().strip()
        to_addr   = self._to_edit.text().strip()
        cc_addr   = "" if self._employee_only else self._cc_edit.text().strip()
        subject   = self._subj_edit.text().strip()

        if not to_addr:
            QMessageBox.warning(self, "Missing", "To address is required.")
            return

        html = _prepare_html_for_email(self._body_edit.toHtml())

        # Late substitution: {password}
        if self._pwd_row.isVisible():
            import html as html_mod
            pwd  = html_mod.escape(self._pwd_edit.text())
            html = html.replace("{password}", pwd)

        # Late substitution: {app_checklist}
        if self._checklist_frame.isVisible():
            html = html.replace("{app_checklist}",
                                self._build_checklist_html())

        try:
            if sys.platform == "win32":
                from email_client.outlook_win import send_compose_window
            else:
                from email_client.apple_mail import send_compose_window
            send_compose_window(
                to=to_addr, cc=cc_addr, subject=subject,
                body=html, from_addr=from_addr,
            )
            self.accept()
        except Exception as e:
            QMessageBox.critical(
                self, "Email Error",
                f"Could not open email client:\n{e}\n\n"
                "Make sure Outlook (Windows) or Apple Mail (macOS) is installed.")

    def get_from_address(self) -> str:
        return self._from_edit.text().strip()
