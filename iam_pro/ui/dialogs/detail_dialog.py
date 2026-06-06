from __future__ import annotations

from PySide6.QtCore import Signal
from PySide6.QtWidgets import (
    QDialog, QDialogButtonBox, QFrame, QHBoxLayout, QLabel,
    QPushButton, QScrollArea, QSizePolicy, QTabWidget,
    QVBoxLayout, QWidget,
)

from core.database import Database
from core.models import Request


class DetailDialog(QDialog):
    """Floating detail popup: Info tab + History (audit) tab."""

    edit_requested = Signal(object)  # Request

    def __init__(self, req: Request, db: Database, parent=None) -> None:
        super().__init__(parent)
        self._req = req
        self._db  = db
        self.setWindowTitle(f"Request Detail — {req.req_num}")
        self.setMinimumSize(580, 560)
        self.resize(640, 640)
        self._build_ui()

    def _build_ui(self) -> None:
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(0)

        # Header bar
        hdr = QFrame()
        hdr.setStyleSheet("background:#5C6BC0;")
        hdr.setFixedHeight(52)
        hlay = QHBoxLayout(hdr)
        hlay.setContentsMargins(20, 0, 20, 0)

        lbl_num = QLabel(self._req.req_num)
        lbl_num.setStyleSheet(
            "color:#fff;font-size:17px;font-weight:700;background:transparent;")
        hlay.addWidget(lbl_num)
        hlay.addStretch()

        lbl_status = QLabel(f"[{self._req.status}]")
        lbl_status.setStyleSheet(
            "color:#fff;font-size:13px;font-weight:600;background:transparent;")
        hlay.addWidget(lbl_status)
        lay.addWidget(hdr)

        # Tabs
        tabs = QTabWidget()
        tabs.setDocumentMode(True)
        lay.addWidget(tabs, 1)

        tabs.addTab(self._build_info_tab(), "  Info  ")
        tabs.addTab(self._build_history_tab(), "  History  ")

        # Bottom bar
        bottom = QWidget()
        blay = QHBoxLayout(bottom)
        blay.setContentsMargins(16, 8, 16, 12)

        edit_btn = QPushButton("✏  Edit This Request")
        edit_btn.setMinimumHeight(38)
        edit_btn.clicked.connect(self._on_edit)
        blay.addWidget(edit_btn)
        blay.addStretch()

        close_btn = QPushButton("Close")
        close_btn.setObjectName("SecBtn")
        close_btn.setMinimumHeight(38)
        close_btn.clicked.connect(self.accept)
        blay.addWidget(close_btn)

        lay.addWidget(bottom)

    # ── Info tab ──────────────────────────────────────────────────────────────

    def _build_info_tab(self) -> QWidget:
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)

        body = QWidget()
        vlay = QVBoxLayout(body)
        vlay.setContentsMargins(20, 16, 20, 16)
        vlay.setSpacing(6)

        req = self._req
        rows = [
            ("Created",     str(req.created_at)[:16] if req.created_at else "—"),
            ("Due Date",    str(req.due_date)[:16]   if req.due_date   else "—"),
            ("Type",        req.req_type),
            ("Application", req.app_name),
            ("Employee",    req.full_name),
            ("Email",       req.emp_email),
            ("Short ID",    req.short_id),
            ("Emp #",       req.emp_num),
            ("Requester",   req.req_email),
            ("IA Action",   req.ia_action),
        ]

        # SLA status
        from ui.views.reports_view import _sla_status
        due_str = str(req.due_date) if req.due_date else None
        sla_txt = _sla_status(due_str, req.status)
        rows.append(("SLA Status", sla_txt))

        for label, value in rows:
            self._det_row(vlay, label, value)

        # IA Codes block
        vlay.addSpacing(8)
        vlay.addWidget(QLabel("IA Codes:", objectName="FieldLabel"))
        ia_lbl = QLabel(req.ia_codes or "—")
        ia_lbl.setWordWrap(True)
        ia_lbl.setStyleSheet(
            "font-family: 'Menlo', 'Consolas', monospace;"
            "padding: 8px; border-radius:4px;")
        ia_lbl.setSizePolicy(QSizePolicy.Policy.Expanding,
                              QSizePolicy.Policy.Preferred)
        vlay.addWidget(ia_lbl)

        # Notes block
        vlay.addSpacing(8)
        vlay.addWidget(QLabel("Notes:", objectName="FieldLabel"))
        notes_lbl = QLabel(req.notes or "—")
        notes_lbl.setWordWrap(True)
        notes_lbl.setStyleSheet(
            "font-family: 'Menlo', 'Consolas', monospace;"
            "padding: 8px; border-radius:4px;")
        notes_lbl.setSizePolicy(QSizePolicy.Policy.Expanding,
                                 QSizePolicy.Policy.Preferred)
        vlay.addWidget(notes_lbl)
        vlay.addStretch()

        scroll.setWidget(body)
        return scroll

    def _det_row(self, parent_lay: QVBoxLayout,
                 label: str, value: str) -> None:
        row = QWidget()
        lay = QHBoxLayout(row)
        lay.setContentsMargins(0, 2, 0, 2)

        lbl = QLabel(f"{label}:")
        lbl.setObjectName("FieldLabel")
        lbl.setFixedWidth(110)
        lbl.setAlignment(
            __import__("PySide6.QtCore", fromlist=["Qt"]).Qt
            .AlignmentFlag.AlignRight |
            __import__("PySide6.QtCore", fromlist=["Qt"]).Qt
            .AlignmentFlag.AlignTop)
        lay.addWidget(lbl)

        val = QLabel(value)
        val.setWordWrap(True)
        lay.addWidget(val, 1)
        parent_lay.addWidget(row)

    # ── History tab ───────────────────────────────────────────────────────────

    def _build_history_tab(self) -> QWidget:
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)

        body = QWidget()
        vlay = QVBoxLayout(body)
        vlay.setContentsMargins(20, 16, 20, 16)
        vlay.setSpacing(0)

        entries = self._db.get_audit_entries(self._req.id)
        if not entries:
            vlay.addWidget(QLabel("No audit history yet.", objectName="FieldLabel"))
        else:
            # Group by (timestamp, action)
            from collections import defaultdict
            groups: dict = defaultdict(list)
            for e in entries:
                groups[(e.timestamp, e.action)].append(e)

            for (ts, action), items in groups.items():
                # Event header
                hdr = QLabel(f"  {str(ts)[:16]}  ·  {action.title()}")
                hdr.setStyleSheet(
                    "font-weight:600; padding:6px 0 4px 0; background:transparent;")
                vlay.addWidget(hdr)

                for item in items:
                    if item.field:
                        old = item.old_value or ""
                        new = item.new_value or ""
                        line = (f"  ├─ {item.field}: "
                                f"{old!r} → {new!r}"
                                if old else f"  ├─ {item.field}: {new!r}")
                        lbl = QLabel(line)
                        lbl.setObjectName("FieldLabel")
                        lbl.setStyleSheet(
                            "font-family: 'Menlo', 'Consolas', monospace;"
                            "font-size:12px; background:transparent;")
                        vlay.addWidget(lbl)
                    elif item.new_value:
                        # Legacy entry
                        lbl = QLabel(f"  {item.new_value}")
                        lbl.setObjectName("FieldLabel")
                        lbl.setWordWrap(True)
                        vlay.addWidget(lbl)

                vlay.addSpacing(8)

        vlay.addStretch()
        scroll.setWidget(body)
        return scroll

    # ── Edit ──────────────────────────────────────────────────────────────────

    def _on_edit(self) -> None:
        self.edit_requested.emit(self._req)
        self.accept()
