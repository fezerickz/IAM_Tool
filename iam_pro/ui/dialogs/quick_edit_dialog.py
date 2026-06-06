from __future__ import annotations

from PySide6.QtWidgets import (
    QComboBox, QDialog, QFormLayout, QHBoxLayout,
    QLabel, QLineEdit, QMessageBox, QPushButton,
    QVBoxLayout, QWidget,
)

from core.database import Database
from core.models import REQUEST_TYPES, STATUSES
from core.models import Request


class QuickEditDialog(QDialog):
    """Compact field-level editor for fixing a request directly from Reports.

    Shows only the fields most likely to need correction.  Full editing is
    still available by loading the record in Form Manager.
    """

    def __init__(self, req: Request, db: Database, parent=None) -> None:
        super().__init__(parent)
        self._req = req
        self._db  = db
        self.setWindowTitle(f"Quick Edit — {req.req_num or '(no #)'}")
        self.setMinimumWidth(460)
        self.resize(500, 380)
        self._build_ui()

    def _build_ui(self) -> None:
        lay = QVBoxLayout(self)
        lay.setContentsMargins(20, 16, 20, 12)
        lay.setSpacing(10)

        lay.addWidget(QLabel(
            "Edit the fields below. Changes are saved immediately.\n"
            "For full editing open the record in Form Manager.",
            objectName="FieldLabel"))

        form = QFormLayout()
        form.setSpacing(10)
        form.setLabelAlignment(
            __import__("PySide6.QtCore", fromlist=["Qt"]).Qt
            .AlignmentFlag.AlignRight)

        def lbl(t):
            l = QLabel(t, objectName="FieldLabel")
            return l

        # Req #
        self._req_num = QLineEdit(self._req.req_num or "")
        form.addRow(lbl("Request #"), self._req_num)

        # Status
        self._status = QComboBox()
        self._status.addItems(STATUSES)
        # Normalise status for display — strip + title-case match
        cur = (self._req.status or "Open").strip()
        idx = next((i for i, s in enumerate(STATUSES)
                    if s.lower() == cur.lower()), 0)
        self._status.setCurrentIndex(idx)
        form.addRow(lbl("Status"), self._status)

        # Request type
        self._req_type = QComboBox()
        self._req_type.addItems(REQUEST_TYPES)
        cur_type = (self._req.req_type or "Add").strip()
        idx_t = next((i for i, t in enumerate(REQUEST_TYPES)
                      if t.lower() == cur_type.lower()), 0)
        self._req_type.setCurrentIndex(idx_t)
        form.addRow(lbl("Request Type"), self._req_type)

        # Full Name
        self._full_name = QLineEdit(self._req.full_name or "")
        form.addRow(lbl("Full Name"), self._full_name)

        # App Name
        self._app_name = QLineEdit(self._req.app_name or "")
        form.addRow(lbl("Application Name"), self._app_name)

        # Short ID
        self._short_id = QLineEdit(self._req.short_id or "")
        form.addRow(lbl("Short ID"), self._short_id)

        # Employee #
        self._emp_num = QLineEdit(self._req.emp_num or "")
        form.addRow(lbl("Employee #"), self._emp_num)

        lay.addLayout(form)
        lay.addStretch()

        # Buttons
        btn_row = QWidget()
        blay = QHBoxLayout(btn_row)
        blay.setContentsMargins(0, 0, 0, 0)
        blay.setSpacing(8)
        blay.addStretch()

        btn_save = QPushButton("Save Changes")
        btn_save.setMinimumHeight(36)
        btn_save.clicked.connect(self._save)
        blay.addWidget(btn_save)

        btn_cancel = QPushButton("Cancel")
        btn_cancel.setObjectName("SecBtn")
        btn_cancel.setMinimumHeight(36)
        btn_cancel.clicked.connect(self.reject)
        blay.addWidget(btn_cancel)

        lay.addWidget(btn_row)

    def _save(self) -> None:
        new_status   = self._status.currentText()
        new_req_type = self._req_type.currentText()
        new_full     = self._full_name.text().strip()
        new_app      = self._app_name.text().strip()
        new_short    = self._short_id.text().strip()
        new_emp_num  = self._emp_num.text().strip()
        new_req_num  = self._req_num.text().strip()

        changes = {}
        if new_req_num  != (self._req.req_num   or ""):
            changes["req_num"]   = new_req_num
        if new_status   != (self._req.status    or "").strip():
            changes["status"]    = new_status
            # Set closed_at if closing
            if new_status == "Closed" and not self._req.closed_at:
                from datetime import datetime
                changes["closed_at"] = datetime.now().strftime(
                    "%Y-%m-%d %H:%M:%S")
        if new_req_type != (self._req.req_type  or "").strip():
            changes["req_type"]  = new_req_type
        if new_full     != (self._req.full_name or ""):
            changes["full_name"] = new_full
        if new_app      != (self._req.app_name  or ""):
            changes["app_name"]  = new_app
        if new_short    != (self._req.short_id  or ""):
            changes["short_id"]  = new_short
        if new_emp_num  != (self._req.emp_num   or ""):
            changes["emp_num"]   = new_emp_num

        if not changes:
            QMessageBox.information(self, "No changes", "Nothing was modified.")
            return

        self._db.repair_record(self._req.id, changes)
        self.accept()
