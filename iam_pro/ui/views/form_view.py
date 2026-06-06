from __future__ import annotations

import re
from typing import Optional

from datetime import datetime, timedelta

from PySide6.QtCore import Qt, QTimer, Signal
from PySide6.QtWidgets import (
    QApplication, QComboBox, QFrame, QGridLayout, QHBoxLayout,
    QLabel, QPushButton, QRadioButton, QScrollArea,
    QSizePolicy, QVBoxLayout, QWidget,
)

from core.database import Database
from core.models import IA_ACTIONS, REQUEST_TYPES, STATUSES, Request
from ui.widgets.ghost_entry import GhostEntry
from ui.widgets.ia_editor import IaEditor
from ui.widgets.notes_editor import NotesEditor

_EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
_REQ_RE   = re.compile(r"^(REQ|RITM|INC)", re.IGNORECASE)

_FIELD_LIMITS = {
    "req_num":   15, "full_name": 60, "emp_num":  15,
    "emp_email": 80, "short_id":  20, "req_email": 80, "app_name": 80,
}


class FormView(QWidget):
    """Form Manager view — create / edit access requests."""

    request_saved          = Signal()       # triggers KPI + table refresh
    email_requested        = Signal(object) # passes Request to single-email dialog
    access_emails_requested = Signal(object) # passes Request to two-email access flow

    def __init__(self, db: Database, parent=None) -> None:
        super().__init__(parent)
        self._db               = db
        self._record_id: Optional[int] = None
        self._snapshot: dict[str, str] = {}  # field values at last save
        self._ac_cache: dict           = {}

        # Debounce timer — fires _perform_autosave 800 ms after last change
        self._save_timer = QTimer(self)
        self._save_timer.setSingleShot(True)
        self._save_timer.setInterval(800)
        self._save_timer.timeout.connect(self._perform_autosave)

        self._build_ui()
        self.refresh_template_combo()

    # ──────────────────────────────────────────────────────────────────────────
    #  UI construction
    # ──────────────────────────────────────────────────────────────────────────

    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        # ── Header ─────────────────────────────────────────────────────────
        header = QWidget()
        header.setObjectName("ViewHeader")
        hlay = QHBoxLayout(header)
        hlay.setContentsMargins(24, 16, 24, 12)

        title = QLabel("Form Manager")
        title.setObjectName("ViewTitle")
        hlay.addWidget(title)
        hlay.addStretch()

        # Aging badge — hidden until a record with a due date is loaded
        self._aging_badge = QLabel("")
        self._aging_badge.setObjectName("AgingBadge")
        self._aging_badge.hide()
        hlay.addWidget(self._aging_badge)

        hlay.addSpacing(8)

        # Save indicator
        self._save_lbl = QLabel("")
        self._save_lbl.setObjectName("SaveIndicator")
        hlay.addWidget(self._save_lbl)

        root.addWidget(header)

        # Duplicate warning banner — hidden until duplicates found
        self._dup_banner = QFrame()
        self._dup_banner.setObjectName("DupWarning")
        dup_lay = QHBoxLayout(self._dup_banner)
        dup_lay.setContentsMargins(10, 4, 10, 4)
        dup_lay.setSpacing(10)
        self._dup_text = QLabel()
        self._dup_text.setObjectName("DupWarningText")
        dup_lay.addWidget(self._dup_text, 1)
        self._dup_view_btn = QPushButton("View →")
        self._dup_view_btn.setObjectName("DupViewBtn")
        self._dup_view_btn.clicked.connect(self._show_dup_list)
        dup_lay.addWidget(self._dup_view_btn)
        self._dup_banner.hide()
        self._dup_records: list = []

        # Aging timer — refreshes badge every 60 s while a record is loaded
        self._aging_timer = QTimer(self)
        self._aging_timer.setInterval(60_000)
        self._aging_timer.timeout.connect(self._update_aging_badge)

        # ── Scroll area ────────────────────────────────────────────────────
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        root.addWidget(scroll, 1)

        body = QWidget()
        body.setObjectName("ContentArea")
        scroll.setWidget(body)
        body_lay = QVBoxLayout(body)
        body_lay.setContentsMargins(24, 20, 24, 24)
        body_lay.setSpacing(0)

        # Template + action row
        tmpl_row = QWidget()
        tlay = QHBoxLayout(tmpl_row)
        tlay.setContentsMargins(0, 0, 0, 12)
        tlay.setSpacing(8)

        tlay.addWidget(QLabel("Template:"))
        self._tmpl_combo = QComboBox()
        self._tmpl_combo.setMinimumWidth(160)
        self._tmpl_combo.activated.connect(self._apply_template)
        tlay.addWidget(self._tmpl_combo)

        btn_tmpl = QPushButton("Templates")
        btn_tmpl.setObjectName("SecBtn")
        btn_tmpl.setToolTip("Manage form templates")
        btn_tmpl.clicked.connect(self._open_templates)
        tlay.addWidget(btn_tmpl)

        btn_email_tmpl = QPushButton("Emails")
        btn_email_tmpl.setObjectName("SecBtn")
        btn_email_tmpl.setToolTip("Manage email templates")
        btn_email_tmpl.clicked.connect(self._open_email_templates)
        tlay.addWidget(btn_email_tmpl)
        tlay.addStretch()
        body_lay.addWidget(tmpl_row)
        body_lay.addWidget(self._dup_banner)

        # ── Form grid ──────────────────────────────────────────────────────
        card = QFrame()
        card.setObjectName("Card")
        grid = QGridLayout(card)
        grid.setContentsMargins(20, 20, 20, 20)
        grid.setHorizontalSpacing(12)
        grid.setVerticalSpacing(10)
        grid.setColumnStretch(1, 1)
        body_lay.addWidget(card)
        body_lay.addStretch()

        row = 0

        # ── Group 1: Request ───────────────────────────────────────────────
        row = self._add_entry(grid, row, "Request / Incident #",
                              "req_num", copy=True, upper=True)
        row = self._add_combo(grid, row, "Request Type", "req_type",
                              REQUEST_TYPES)
        row = self._add_entry(grid, row, "Application Name",
                              "app_name", copy=True, ghost=True)
        row = self._sep(grid, row)

        # ── Group 2: Employee ──────────────────────────────────────────────
        row = self._add_entry(grid, row, "Full Name",       "full_name", copy=True)
        row = self._add_entry(grid, row, "Employee Email",  "emp_email", copy=True)
        row = self._add_entry(grid, row, "Short ID",        "short_id",  copy=True)
        row = self._add_entry(grid, row, "Employee #",      "emp_num",   copy=True)
        row = self._add_entry(grid, row, "Role",            "role",
                              ghost=True)
        row = self._add_entry(grid, row, "Requester Email", "req_email",
                              copy=True, ghost=True)
        row = self._sep(grid, row)

        # ── Group 3: IA ────────────────────────────────────────────────────
        row = self._add_ia_action(grid, row)
        row = self._add_ia_codes(grid, row)
        row = self._add_notes(grid, row)  # labelled "Work Notes"
        row = self._sep(grid, row)

        # ── Group 4: Status ────────────────────────────────────────────────
        row = self._add_status(grid, row)

        # ── Action buttons ─────────────────────────────────────────────────
        btn_row = QWidget()
        blay = QHBoxLayout(btn_row)
        blay.setContentsMargins(0, 20, 0, 0)
        blay.setSpacing(10)

        self._btn_save = QPushButton("💾  Save Request")
        self._btn_save.setMinimumHeight(40)
        self._btn_save.clicked.connect(self.save_request)
        blay.addWidget(self._btn_save)

        btn_email = QPushButton("✉  Draft Email")
        btn_email.setMinimumHeight(40)
        btn_email.clicked.connect(self._on_email)
        blay.addWidget(btn_email)

        self._btn_access = QPushButton("📨  Access Emails")
        self._btn_access.setObjectName("SecBtn")
        self._btn_access.setMinimumHeight(40)
        self._btn_access.setToolTip(
            "Send the two access-grant emails in sequence:\n"
            "1. UserID email  →  employee + requestor (CC)\n"
            "2. Password email →  employee only (no CC)\n\n"
            "Templates: \"Access Granted – UserID\" and "
            "\"Access Granted – Password\"")
        self._btn_access.clicked.connect(self._on_send_access_emails)
        blay.addWidget(self._btn_access)

        btn_new = QPushButton("＋  New Request")
        btn_new.setObjectName("SecBtn")
        btn_new.setMinimumHeight(40)
        btn_new.clicked.connect(self.clear_form)
        blay.addWidget(btn_new)
        blay.addStretch()

        body_lay.insertWidget(body_lay.count() - 1, btn_row)

    # ── Widget factories ──────────────────────────────────────────────────────

    def _lbl(self, text: str) -> QLabel:
        l = QLabel(text)
        l.setObjectName("FieldLabel")
        l.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        l.setFixedWidth(120)
        return l

    def _add_entry(self, grid: QGridLayout, row: int, label: str,
                   key: str, copy: bool = False,
                   ghost: bool = False, upper: bool = False) -> int:
        grid.addWidget(self._lbl(label), row, 0)

        container = QWidget()
        clay = QHBoxLayout(container)
        clay.setContentsMargins(0, 0, 0, 0)
        clay.setSpacing(6)

        if ghost:
            w = GhostEntry()
            w.accepted.connect(lambda: self._focus_next(key))
        else:
            from PySide6.QtWidgets import QLineEdit
            w = GhostEntry()  # use GhostEntry everywhere for consistency

        w.setObjectName(key)
        if upper:
            w.textEdited.connect(lambda t, ww=w: self._force_upper(t, ww))
            w.editingFinished.connect(lambda ww=w: self._on_req_num_committed(ww))

        if key == "full_name":
            w.editingFinished.connect(self._autofill_from_name)
            w.editingFinished.connect(self._check_duplicates)
        if key == "emp_num":
            w.editingFinished.connect(self._check_duplicates)
        if key in ("emp_email", "req_email"):
            w.editingFinished.connect(lambda k=key: self._validate_email(k))

        w.textEdited.connect(self._schedule_autosave)
        clay.addWidget(w, 1)

        if copy:
            cb = QPushButton("⧉")
            cb.setObjectName("CopyBtn")
            cb.setToolTip(f"Copy {label}")
            cb.clicked.connect(lambda _, ww=w: self._copy(ww.text()))
            clay.addWidget(cb)

        grid.addWidget(container, row, 1)

        if not hasattr(self, "_fields"):
            self._fields: dict[str, GhostEntry] = {}
        self._fields[key] = w
        return row + 1

    def _add_combo(self, grid: QGridLayout, row: int, label: str,
                   key: str, values: list[str]) -> int:
        grid.addWidget(self._lbl(label), row, 0)
        cb = QComboBox()
        cb.addItems(values)
        cb.currentTextChanged.connect(self._schedule_autosave)
        grid.addWidget(cb, row, 1)
        if not hasattr(self, "_combos"):
            self._combos: dict[str, QComboBox] = {}
        self._combos[key] = cb
        return row + 1

    def _add_ia_action(self, grid: QGridLayout, row: int) -> int:
        grid.addWidget(self._lbl("IA Code Action"), row, 0,
                       alignment=Qt.AlignmentFlag.AlignRight |
                                 Qt.AlignmentFlag.AlignTop)
        cont = QWidget()
        lay  = QHBoxLayout(cont)
        lay.setContentsMargins(0, 0, 0, 0)
        self._ia_action_btns: dict[str, QRadioButton] = {}
        for val in IA_ACTIONS:
            rb = QRadioButton(val)
            rb.toggled.connect(self._schedule_autosave)
            lay.addWidget(rb)
            self._ia_action_btns[val] = rb
        self._ia_action_btns["Add"].setChecked(True)
        lay.addStretch()
        grid.addWidget(cont, row, 1)
        return row + 1

    def _add_ia_codes(self, grid: QGridLayout, row: int) -> int:
        grid.addWidget(self._lbl("IA Codes"), row, 0,
                       alignment=Qt.AlignmentFlag.AlignRight |
                                 Qt.AlignmentFlag.AlignTop)
        self._ia_editor = IaEditor()
        self._ia_editor.setFixedHeight(100)
        self._ia_editor.changed.connect(self._schedule_autosave)
        grid.addWidget(self._ia_editor, row, 1)
        return row + 1

    def _add_notes(self, grid: QGridLayout, row: int) -> int:
        # Label column: "Work Notes" label + 📌 snippets button stacked vertically
        lbl_cont = QWidget()
        lbl_vlay = QVBoxLayout(lbl_cont)
        lbl_vlay.setContentsMargins(0, 0, 0, 0)
        lbl_vlay.setSpacing(4)
        lbl_vlay.addWidget(self._lbl("Work Notes"),
                           alignment=Qt.AlignmentFlag.AlignRight)
        snip_btn = QPushButton("📌")
        snip_btn.setObjectName("CopyBtn")
        snip_btn.setToolTip("Insert a snippet")
        snip_btn.setFixedSize(26, 26)
        snip_btn.clicked.connect(self._open_snippets)
        lbl_vlay.addWidget(snip_btn, alignment=Qt.AlignmentFlag.AlignRight)
        lbl_vlay.addStretch()
        grid.addWidget(lbl_cont, row, 0,
                       alignment=Qt.AlignmentFlag.AlignRight |
                                 Qt.AlignmentFlag.AlignTop)

        self._notes_editor = NotesEditor()
        self._notes_editor.setMinimumHeight(200)
        self._notes_editor.setSizePolicy(QSizePolicy.Policy.Expanding,
                                          QSizePolicy.Policy.Expanding)
        self._notes_editor.changed.connect(self._schedule_autosave)
        grid.addWidget(self._notes_editor, row, 1)
        return row + 1

    def _add_status(self, grid: QGridLayout, row: int) -> int:
        grid.addWidget(self._lbl("Status"), row, 0,
                       alignment=Qt.AlignmentFlag.AlignRight |
                                 Qt.AlignmentFlag.AlignTop)
        cont = QWidget()
        lay  = QHBoxLayout(cont)
        lay.setContentsMargins(0, 0, 0, 0)
        self._status_btns: dict[str, QRadioButton] = {}
        for s in STATUSES:
            rb = QRadioButton(s)
            rb.toggled.connect(self._schedule_autosave)
            lay.addWidget(rb)
            self._status_btns[s] = rb
        self._status_btns["Open"].setChecked(True)
        lay.addStretch()
        grid.addWidget(cont, row, 1)
        return row + 1

    def _sep(self, grid: QGridLayout, row: int) -> int:
        sep = QFrame()
        sep.setObjectName("SectionSep")
        sep.setFrameShape(QFrame.Shape.HLine)
        grid.addWidget(sep, row, 0, 1, 2)
        return row + 1

    # ── Autosave ──────────────────────────────────────────────────────────────

    def _schedule_autosave(self, *_) -> None:
        """Restart the 800 ms debounce timer if a req number is present."""
        if self._get_field("req_num"):
            self._set_save_state("saving")
            self._save_timer.start()

    def _perform_autosave(self) -> None:
        req_num = self._get_field("req_num")
        if not req_num:
            return
        req = self._collect_request()
        changed = self._diff(req)
        rid = self._db.save_request(req, changed)
        self._record_id = rid
        req.id = rid
        self._snapshot = self._snapshot_fields()
        self._btn_save.setText("💾  Update Request")
        self._set_save_state("saved")
        QTimer.singleShot(2000, lambda: self._set_save_state(""))
        self.request_saved.emit()

    def _set_save_state(self, state: str) -> None:
        icons = {"saving": "⊙ Saving…", "saved": "✓ Saved", "": ""}
        self._save_lbl.setText(icons.get(state, ""))
        self._save_lbl.setProperty("state", state)
        self._save_lbl.style().unpolish(self._save_lbl)
        self._save_lbl.style().polish(self._save_lbl)

    # ── Explicit save ─────────────────────────────────────────────────────────

    def save_request(self) -> None:
        req_num = self._get_field("req_num")
        if not req_num:
            from PySide6.QtWidgets import QMessageBox
            QMessageBox.warning(self, "Required", "Request # is required.")
            return
        if not self._get_field("full_name"):
            from PySide6.QtWidgets import QMessageBox
            QMessageBox.warning(self, "Required", "Full Name is required.")
            return
        self._save_timer.stop()
        self._perform_autosave()

    # ── Request # committed ───────────────────────────────────────────────────

    def _on_req_num_committed(self, widget: GhostEntry) -> None:
        val = widget.text().strip()
        if not val:
            return
        existing = self._db.get_request_by_num(val)
        if existing:
            self.load_request(existing)
        else:
            if not self._record_id:
                self._record_id = self._db.create_draft(val)
                self._snapshot  = self._snapshot_fields()
                self._btn_save.setText("💾  Update Request")

    # ── Load / clear ──────────────────────────────────────────────────────────

    def load_request(self, req: Request) -> None:
        # Flush any pending autosave for the previously-edited record before
        # switching, so unsaved field values are not silently discarded.
        if self._save_timer.isActive():
            self._save_timer.stop()
            self._perform_autosave()
        else:
            self._save_timer.stop()
        self._record_id = req.id

        self._set_field("req_num",   req.req_num)
        self._set_field("full_name", req.full_name)
        self._set_field("emp_email", req.emp_email)
        self._set_field("short_id",  req.short_id)
        self._set_field("emp_num",   req.emp_num)
        self._set_field("role",      req.role)
        self._set_field("req_email", req.req_email)
        self._set_field("app_name",  req.app_name)

        self._combos["req_type"].setCurrentText(req.req_type)

        for val, rb in self._ia_action_btns.items():
            rb.setChecked(val == req.ia_action)

        self._ia_editor.blockSignals(True)
        self._ia_editor.setPlainText(req.ia_codes)
        self._ia_editor.blockSignals(False)

        self._notes_editor.blockSignals(True)
        self._notes_editor.setPlainText(req.notes)
        self._notes_editor.blockSignals(False)

        for s, rb in self._status_btns.items():
            rb.setChecked(s == req.status)

        self._snapshot = self._snapshot_fields()
        self._btn_save.setText("💾  Update Request")
        self._set_save_state("")
        self._update_aging_badge(req)
        self._aging_timer.start()
        self._check_duplicates()

    def clear_form(self) -> None:
        if self._save_timer.isActive():
            self._save_timer.stop()
            self._perform_autosave()
        else:
            self._save_timer.stop()
        self._aging_timer.stop()
        self._record_id = None
        self._snapshot  = {}
        for w in self._fields.values():
            w.clear()
        self._combos["req_type"].setCurrentIndex(0)
        self._ia_action_btns["Add"].setChecked(True)
        self._ia_editor.clear()
        self._notes_editor.clear()
        self._status_btns["Open"].setChecked(True)
        self._tmpl_combo.setCurrentIndex(0)
        self._btn_save.setText("💾  Save Request")
        self._set_save_state("")
        self._aging_badge.hide()
        self._dup_banner.hide()
        self._dup_records = []

    # ── Templates ─────────────────────────────────────────────────────────────

    def refresh_template_combo(self) -> None:
        self._tmpl_combo.blockSignals(True)
        self._tmpl_combo.clear()
        self._tmpl_combo.addItem("Select template…")
        for t in self._db.list_templates():
            self._tmpl_combo.addItem(t.name)
        self._tmpl_combo.blockSignals(False)

    def _apply_template(self, idx: int) -> None:
        if idx <= 0:
            return
        name = self._tmpl_combo.currentText()
        for t in self._db.list_templates():
            if t.name == name:
                self._set_field("app_name", t.app_name)
                self._ia_editor.setPlainText(t.ia_codes)
                self._notes_editor.setPlainText(t.notes)
                break

    def _open_templates(self) -> None:
        from ui.dialogs.template_manager import TemplateManagerDialog
        dlg = TemplateManagerDialog(self._db, mode="form", parent=self)
        dlg.exec()
        self.refresh_template_combo()

    def _open_email_templates(self) -> None:
        from ui.dialogs.template_manager import TemplateManagerDialog
        dlg = TemplateManagerDialog(self._db, mode="email", parent=self)
        dlg.exec()

    # ── Email ─────────────────────────────────────────────────────────────────

    def _on_email(self) -> None:
        req = self._collect_request()
        self.email_requested.emit(req)

    def _on_send_access_emails(self) -> None:
        req = self._collect_request()
        self.access_emails_requested.emit(req)

    # ── Autocomplete refresh ──────────────────────────────────────────────────

    def refresh_autocomplete(self, cache: dict) -> None:
        self._ac_cache = cache
        for key in ("role", "req_email", "app_name"):
            w = self._fields.get(key)
            if w:
                w.set_cache(cache.get(key, []))
        self._notes_editor.set_autocomplete_caches(
            cache.get("_labels", {}),
            cache.get("_bigrams", {}),
            cache.get("_words", {}),
        )

    def apply_token_colors(self, tokens: dict) -> None:
        self._notes_editor.set_colors(
            tokens["hash_fg"], tokens["label_fg"], tokens["dup_bg"])
        self._ia_editor.set_dup_color(tokens["dup_bg"])

    # ── Helpers ───────────────────────────────────────────────────────────────

    def _get_field(self, key: str) -> str:
        w = self._fields.get(key)
        return w.text().strip() if w else ""

    def _set_field(self, key: str, value: str) -> None:
        w = self._fields.get(key)
        if w:
            w.blockSignals(True)
            w.setText(value)
            w.blockSignals(False)

    def _ia_action(self) -> str:
        for val, rb in self._ia_action_btns.items():
            if rb.isChecked():
                return val
        return "Add"

    def _status(self) -> str:
        for val, rb in self._status_btns.items():
            if rb.isChecked():
                return val
        return "Open"

    def _collect_request(self) -> Request:
        req = Request(
            id        = self._record_id,
            req_type  = self._combos["req_type"].currentText(),
            req_num   = self._get_field("req_num"),
            full_name = self._get_field("full_name"),
            emp_email = self._get_field("emp_email"),
            short_id  = self._get_field("short_id"),
            emp_num   = self._get_field("emp_num"),
            role      = self._get_field("role"),
            req_email = self._get_field("req_email"),
            app_name  = self._get_field("app_name"),
            ia_action = self._ia_action(),
            ia_codes  = self._ia_editor.toPlainText().strip(),
            notes     = self._notes_editor.toPlainText().strip(),
            status    = self._status(),
        )
        # Enforce field limits
        for fld, lim in _FIELD_LIMITS.items():
            val = getattr(req, fld, "")
            if val and len(val) > lim:
                setattr(req, fld, val[:lim])
        return req

    def _snapshot_fields(self) -> dict[str, str]:
        r = self._collect_request()
        return {
            "req_type":  r.req_type,  "req_num":   r.req_num,
            "full_name": r.full_name, "emp_email": r.emp_email,
            "short_id":  r.short_id,  "emp_num":   r.emp_num,
            "role":      r.role,      "req_email": r.req_email,
            "app_name":  r.app_name,  "ia_action": r.ia_action,
            "ia_codes":  r.ia_codes,  "notes":     r.notes,
            "status":    r.status,
        }

    def _diff(self, req: Request) -> dict:
        snap = self._snapshot
        new  = self._snapshot_fields()
        return {
            fld: (snap.get(fld, ""), new[fld])
            for fld in new
            if new[fld] != snap.get(fld, "")
        }

    def _force_upper(self, text: str, widget: GhostEntry) -> None:
        up = text.upper()
        if up != text:
            cursor_pos = widget.cursorPosition()
            widget.blockSignals(True)
            widget.setText(up)
            widget.setCursorPosition(cursor_pos)
            widget.blockSignals(False)

    def _focus_next(self, current_key: str) -> None:
        keys = list(self._fields.keys())
        try:
            idx = keys.index(current_key)
            if idx + 1 < len(keys):
                self._fields[keys[idx + 1]].setFocus()
        except ValueError:
            pass

    def _copy(self, text: str) -> None:
        if text:
            QApplication.clipboard().setText(text)

    def _autofill_from_name(self) -> None:
        name = self._get_field("full_name")
        if not name:
            return
        data = self._db.autofill_from_name(name)
        if data:
            for k, v in data.items():
                if not self._get_field(k):
                    self._set_field(k, v)

    def _validate_email(self, key: str) -> None:
        val = self._get_field(key)
        if val and not _EMAIL_RE.match(val):
            pass  # visual feedback via toast in parent window

    # ── Aging badge ───────────────────────────────────────────────────────────

    def _update_aging_badge(self, req=None) -> None:
        if req is None:
            req = self._collect_request()
            req.id = self._record_id
            if self._record_id:
                stored = self._db.get_request_by_id(self._record_id)
                if stored:
                    req = stored

        _is_closed = bool(req and (req.status or "").strip().lower() == "closed")
        if not req or not req.created_at or _is_closed:
            self._aging_badge.setProperty("sla", "closed")
            age_txt = "Closed" if _is_closed else ""
            self._aging_badge.setText(age_txt)
            self._aging_badge.setVisible(bool(age_txt))
            self._aging_badge.style().unpolish(self._aging_badge)
            self._aging_badge.style().polish(self._aging_badge)
            return

        now  = datetime.now()
        age  = now - req.created_at
        age_h = age.total_seconds() / 3600
        age_txt = (f"{int(age_h)}h" if age_h < 48
                   else f"{age.days}d")

        if req.due_date:
            delta_h = (req.due_date - now).total_seconds() / 3600
            if delta_h < 0:
                sla, prefix = "over", "🔴 Overdue"
                badge = f"{prefix}  ·  open {age_txt}"
            elif delta_h < 24:
                sla, prefix = "warn", "⚠ Due soon"
                badge = f"{prefix}  ·  open {age_txt}"
            else:
                sla, prefix = "ok", "✓ On track"
                badge = f"{prefix}  ·  open {age_txt}"
        else:
            sla   = "ok"
            badge = f"Open · {age_txt}"

        self._aging_badge.setText(badge)
        self._aging_badge.setProperty("sla", sla)
        self._aging_badge.style().unpolish(self._aging_badge)
        self._aging_badge.style().polish(self._aging_badge)
        self._aging_badge.show()

    # ── Duplicate detection ───────────────────────────────────────────────────

    def _check_duplicates(self) -> None:
        name    = self._get_field("full_name")
        emp_num = self._get_field("emp_num")
        if not name and not emp_num:
            self._dup_banner.hide()
            return
        dupes = self._db.find_open_for_employee(
            full_name  = name,
            emp_num    = emp_num,
            exclude_id = self._record_id,
        )
        self._dup_records = dupes
        if dupes:
            noun = "request" if len(dupes) == 1 else "requests"
            who  = name or emp_num
            self._dup_text.setText(
                f"⚠  {len(dupes)} other open {noun} found for {who}")
            self._dup_banner.show()
        else:
            self._dup_banner.hide()

    def _show_dup_list(self) -> None:
        if not self._dup_records:
            return
        from PySide6.QtWidgets import QDialog, QListWidget, QVBoxLayout, QLabel
        dlg = QDialog(self)
        dlg.setWindowTitle("Other Open Requests")
        dlg.setMinimumWidth(460)
        lay = QVBoxLayout(dlg)
        lay.addWidget(QLabel("Click a row to load it in the form:",
                             objectName="FieldLabel"))
        lw = QListWidget()
        for r in self._dup_records:
            age = ""
            if r.created_at:
                h = (datetime.now() - r.created_at).total_seconds() / 3600
                age = f"{int(h)}h" if h < 48 else f"{int(h/24)}d"
            lw.addItem(
                f"  {r.req_num or '—':15}  {r.status:12}  "
                f"{r.app_name[:22]:22}  {age}")
        lay.addWidget(lw)
        from PySide6.QtWidgets import QPushButton, QHBoxLayout, QWidget
        btn_row = QWidget()
        blay = QHBoxLayout(btn_row)
        blay.addStretch()
        btn_load = QPushButton("Load selected")
        btn_load.clicked.connect(lambda: self._load_dup(lw, dlg))
        blay.addWidget(btn_load)
        btn_close = QPushButton("Close")
        btn_close.setObjectName("SecBtn")
        btn_close.clicked.connect(dlg.accept)
        blay.addWidget(btn_close)
        lay.addWidget(btn_row)
        dlg.exec()

    def _load_dup(self, lw, dlg) -> None:
        idx = lw.currentRow()
        if 0 <= idx < len(self._dup_records):
            self.load_request(self._dup_records[idx])
            dlg.accept()

    # ── Snippets ──────────────────────────────────────────────────────────────

    def _open_snippets(self) -> None:
        from ui.dialogs.snippet_dialog import SnippetDialog
        dlg = SnippetDialog(self._db, parent=self)
        dlg.insert_requested.connect(self._insert_snippet)
        dlg.exec()

    def _insert_snippet(self, content: str) -> None:
        cursor = self._notes_editor.textCursor()
        cursor.insertText(content)
        self._notes_editor.setFocus()
