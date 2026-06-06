from __future__ import annotations

from datetime import datetime
from typing import Optional

from PySide6.QtCore import (
    QAbstractTableModel, QModelIndex, QSortFilterProxyModel,
    Qt, Signal,
)
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QComboBox, QFrame, QHBoxLayout, QHeaderView, QLabel,
    QPushButton, QTableView, QVBoxLayout, QWidget,
)

from core.database import Database
from core.models import Request
from ui.widgets.kpi_strip import KpiStrip

_COLS = ("ID", "Date", "Req #", "Employee", "Application", "Status",
         "Due Date", "SLA")

_SLA_COLORS = {
    "dark": {
        "ok":   ("#1B3A1B", "#81C784"),
        "warn": ("#3A2500", "#FFD54F"),
        "over": ("#3A1010", "#EF5350"),
    },
    "light": {
        "ok":   ("#E8F5E9", "#2E7D32"),
        "warn": ("#FFF8E1", "#E65100"),
        "over": ("#FFEBEE", "#B71C1C"),
    },
}


def _sla_status(due_str: Optional[str], status: str) -> str:
    # Normalise: strip whitespace + case-insensitive so legacy data ("closed ",
    # "CLOSED") never falls through to the date comparison and shows Overdue.
    if (status or "").strip().lower() == "closed" or not due_str:
        return "—"
    try:
        due   = datetime.strptime(str(due_str)[:19], "%Y-%m-%d %H:%M:%S")
        delta = (due - datetime.now()).total_seconds() / 3600
        if delta < 0:
            return "🔴 Overdue"
        if delta < 24:
            return "⚠ Due Soon"
        return "✓ On Track"
    except (ValueError, TypeError):
        return "—"


class _RequestModel(QAbstractTableModel):
    def __init__(self) -> None:
        super().__init__()
        self._rows: list[Request] = []
        self._theme = "dark"

    def set_theme(self, theme: str) -> None:
        self._theme = theme
        self.layoutChanged.emit()

    def load(self, rows: list[Request]) -> None:
        self.beginResetModel()
        self._rows = rows
        self.endResetModel()

    def rowCount(self, parent=QModelIndex()) -> int:
        return len(self._rows)

    def columnCount(self, parent=QModelIndex()) -> int:
        return len(_COLS)

    def headerData(self, section: int, orientation, role=Qt.ItemDataRole.DisplayRole):
        if (orientation == Qt.Orientation.Horizontal and
                role == Qt.ItemDataRole.DisplayRole):
            return _COLS[section]
        return None

    def data(self, index: QModelIndex, role=Qt.ItemDataRole.DisplayRole):
        if not index.isValid():
            return None
        req = self._rows[index.row()]
        col = index.column()

        due_str = (req.due_date.strftime("%Y-%m-%d %H:%M:%S")
                   if req.due_date else None)
        sla = _sla_status(due_str, req.status)

        if role == Qt.ItemDataRole.DisplayRole:
            mapping = {
                0: str(req.id),
                1: (req.created_at.strftime("%Y-%m-%d %H:%M")
                    if req.created_at else ""),
                2: req.req_num,
                3: req.full_name,
                4: req.app_name,
                5: req.status,
                6: (req.due_date.strftime("%Y-%m-%d %H:%M")
                    if req.due_date else "—"),
                7: sla,
            }
            return mapping.get(col, "")

        if role == Qt.ItemDataRole.BackgroundRole and col == 7:
            colors = _SLA_COLORS[self._theme]
            if "Overdue" in sla:
                return QColor(colors["over"][0])
            if "Soon" in sla:
                return QColor(colors["warn"][0])
            if "On Track" in sla:
                return QColor(colors["ok"][0])

        if role == Qt.ItemDataRole.ForegroundRole and col == 7:
            colors = _SLA_COLORS[self._theme]
            if "Overdue" in sla:
                return QColor(colors["over"][1])
            if "Soon" in sla:
                return QColor(colors["warn"][1])
            if "On Track" in sla:
                return QColor(colors["ok"][1])

        if role == Qt.ItemDataRole.UserRole:
            return req

        return None

    def get_request(self, proxy_row: int,
                    proxy: QSortFilterProxyModel) -> Optional[Request]:
        src_idx = proxy.mapToSource(proxy.index(proxy_row, 0))
        if src_idx.isValid() and src_idx.row() < len(self._rows):
            return self._rows[src_idx.row()]
        return None


class ReportsView(QWidget):
    """Reports & Data tab."""

    open_request_requested = Signal(object)  # Request object to load in form

    def __init__(self, db: Database, parent=None) -> None:
        super().__init__(parent)
        self._db     = db
        self._theme  = "dark"
        self._model  = _RequestModel()
        self._proxy  = QSortFilterProxyModel()
        self._proxy.setSourceModel(self._model)
        self._proxy.setFilterCaseSensitivity(Qt.CaseSensitivity.CaseInsensitive)
        self._overdue_only = False

        self._build_ui()
        self.refresh()

    # ──────────────────────────────────────────────────────────────────────────
    #  UI
    # ──────────────────────────────────────────────────────────────────────────

    def _build_ui(self) -> None:
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(0)

        # Header
        header = QWidget()
        header.setObjectName("ViewHeader")
        hlay = QHBoxLayout(header)
        hlay.setContentsMargins(24, 16, 24, 12)
        hlay.addWidget(QLabel("Reports & Data", objectName="ViewTitle"))
        lay.addWidget(header)

        content = QWidget()
        clay = QVBoxLayout(content)
        clay.setContentsMargins(24, 16, 24, 16)
        clay.setSpacing(12)
        lay.addWidget(content, 1)

        # KPI strip
        self._kpi = KpiStrip()
        clay.addWidget(self._kpi)

        # Filter bar
        fbar = QFrame()
        fbar.setObjectName("FilterBar")
        flay = QHBoxLayout(fbar)
        flay.setContentsMargins(8, 4, 8, 4)
        flay.setSpacing(8)

        flay.addWidget(QLabel("Filter by:"))
        self._filter_col = QComboBox()
        self._filter_col.addItems(
            ["All Fields", "Req #", "Date", "Employee Name", "App", "Status"])
        self._filter_col.setFixedWidth(130)
        self._filter_col.currentTextChanged.connect(self._on_filter_col_changed)
        flay.addWidget(self._filter_col)

        from ui.widgets.ghost_entry import GhostEntry
        self._filter_val = GhostEntry()
        self._filter_val.setObjectName("SearchEntry")
        self._filter_val.setPlaceholderText(
            "Search all fields — space-separates words (all must match)…")
        self._filter_val.setMinimumWidth(260)
        self._filter_val.returnPressed.connect(self.refresh)
        flay.addWidget(self._filter_val, 1)   # stretch=1: grows with the window

        btn_apply = QPushButton("Apply")
        btn_apply.setObjectName("SecBtn")
        btn_apply.setFixedWidth(70)
        btn_apply.clicked.connect(self.refresh)
        flay.addWidget(btn_apply)

        btn_all = QPushButton("Show All")
        btn_all.setObjectName("SecBtn")
        btn_all.setFixedWidth(80)
        btn_all.clicked.connect(self._reset_filter)
        flay.addWidget(btn_all)

        self._btn_overdue = QPushButton("🔴 Overdue")
        self._btn_overdue.setObjectName("SecBtn")
        self._btn_overdue.setFixedWidth(100)
        self._btn_overdue.clicked.connect(self._toggle_overdue)
        flay.addWidget(self._btn_overdue)

        flay.addStretch()

        self._btn_edit = QPushButton("✏ Edit")
        self._btn_edit.setObjectName("SecBtn")
        self._btn_edit.setToolTip(
            "Edit the selected record's fields (Employee, App, Status, etc.)\n"
            "Also accessible via right-click → Quick Edit fields…")
        self._btn_edit.setEnabled(False)
        self._btn_edit.clicked.connect(self._edit_selected)
        flay.addWidget(self._btn_edit)

        btn_repair = QPushButton("🔧 Repair")
        btn_repair.setObjectName("SecBtn")
        btn_repair.setToolTip(
            "Scan for inconsistent data (wrong status, missing timestamps, "
            "empty fields) and apply auto-fixes")
        btn_repair.clicked.connect(self._open_repair)
        flay.addWidget(btn_repair)

        btn_csv = QPushButton("📤 Export")
        btn_csv.setObjectName("SecBtn")
        btn_csv.setToolTip("Export all records to CSV")
        btn_csv.clicked.connect(self._export_csv)
        flay.addWidget(btn_csv)

        btn_bak = QPushButton("💾 Backup")
        btn_bak.setObjectName("SecBtn")
        btn_bak.setToolTip("Backup database to a folder")
        btn_bak.clicked.connect(self._backup_db)
        flay.addWidget(btn_bak)

        clay.addWidget(fbar)

        # Result count — shown whenever a filter is active
        self._result_lbl = QLabel("")
        self._result_lbl.setObjectName("FieldLabel")
        self._result_lbl.hide()
        clay.addWidget(self._result_lbl)

        # Table
        self._table = QTableView()
        self._table.setModel(self._proxy)
        self._table.setAlternatingRowColors(True)
        self._table.setSelectionBehavior(
            QTableView.SelectionBehavior.SelectRows)
        self._table.setSelectionMode(
            QTableView.SelectionMode.ExtendedSelection)
        self._table.setSortingEnabled(True)
        self._table.verticalHeader().setVisible(False)
        self._table.setShowGrid(False)
        self._table.doubleClicked.connect(self._on_double_click)
        self._table.selectionModel().selectionChanged.connect(
            self._on_selection_changed)

        # Context menu for single or bulk status change
        self._table.setContextMenuPolicy(
            Qt.ContextMenuPolicy.CustomContextMenu)
        self._table.customContextMenuRequested.connect(
            self._on_context_menu)

        hdr = self._table.horizontalHeader()
        hdr.setSectionResizeMode(QHeaderView.ResizeMode.Interactive)
        hdr.setStretchLastSection(True)
        for i, w in enumerate((44, 130, 100, 160, 140, 100, 120, 100)):
            self._table.setColumnWidth(i, w)

        clay.addWidget(self._table, 1)

        # Bulk-action bar — hidden until 2+ rows selected
        self._bulk_bar = QFrame()
        self._bulk_bar.setObjectName("BulkBar")
        bulk_lay = QHBoxLayout(self._bulk_bar)
        bulk_lay.setContentsMargins(10, 4, 10, 4)
        bulk_lay.setSpacing(8)
        self._bulk_count_lbl = QLabel()
        self._bulk_count_lbl.setObjectName("BulkCount")
        bulk_lay.addWidget(self._bulk_count_lbl)
        bulk_lay.addWidget(QLabel("Set status →", objectName="FieldLabel"))
        from core.models import STATUSES
        for s in STATUSES:
            btn = QPushButton(s)
            btn.setObjectName("BulkStatusBtn")
            btn.clicked.connect(lambda _, st=s: self._bulk_set_status(st))
            bulk_lay.addWidget(btn)
        bulk_lay.addStretch()
        btn_clear = QPushButton("Clear selection")
        btn_clear.setObjectName("SecBtn")
        btn_clear.clicked.connect(self._table.clearSelection)
        bulk_lay.addWidget(btn_clear)
        self._bulk_bar.hide()
        clay.addWidget(self._bulk_bar)

        hint = QLabel(
            "Double-click to view details  ·  "
            "Right-click for Quick Edit or status change  ·  "
            "Shift/Ctrl+click to select multiple rows",
            objectName="FieldLabel")
        clay.addWidget(hint)

    # ── Public ────────────────────────────────────────────────────────────────

    def refresh(self) -> None:
        fval = self._filter_val.text().strip()
        rows = self._db.list_requests(
            filter_col   = self._filter_col.currentText(),
            filter_val   = fval,
            overdue_only = self._overdue_only,
        )
        self._model.load(rows)
        self._kpi.refresh(self._db.kpi_data())

        # Result count label
        if fval or self._overdue_only:
            noun = "result" if len(rows) == 1 else "results"
            query_desc = f'"{fval}"' if fval else "overdue filter"
            self._result_lbl.setText(
                f"  {len(rows)} {noun} for {query_desc}"
                + ("  (limited to 200 — refine your search)" if len(rows) == 200 else ""))
            self._result_lbl.show()
        else:
            self._result_lbl.hide()

    def set_theme(self, theme: str) -> None:
        self._theme = theme
        self._model.set_theme(theme)

    # ── Slots ─────────────────────────────────────────────────────────────────

    def _on_filter_col_changed(self, col: str) -> None:
        if col == "All Fields":
            self._filter_val.setPlaceholderText(
                "Search all fields — space-separates words (all must match)…")
        else:
            self._filter_val.setPlaceholderText(f"Filter by {col}…")
        self._filter_val.clear()
        self.refresh()

    def _reset_filter(self) -> None:
        self._filter_col.blockSignals(True)
        self._filter_col.setCurrentIndex(0)   # back to "All Fields"
        self._filter_col.blockSignals(False)
        self._filter_val.setPlaceholderText(
            "Search all fields — space-separates words (all must match)…")
        self._filter_val.clear()
        self._overdue_only = False
        self._btn_overdue.setText("🔴 Overdue")
        self.refresh()

    def _toggle_overdue(self) -> None:
        self._overdue_only = not self._overdue_only
        self._btn_overdue.setText(
            "✅ All" if self._overdue_only else "🔴 Overdue")
        self.refresh()

    def _on_double_click(self, index) -> None:
        req = self._model.get_request(index.row(), self._proxy)
        if req:
            from ui.dialogs.detail_dialog import DetailDialog
            dlg = DetailDialog(req, self._db, parent=self)
            dlg.edit_requested.connect(self.open_request_requested)
            dlg.exec()

    def _on_selection_changed(self) -> None:
        rows = self._table.selectionModel().selectedRows()
        n = len(rows)
        self._btn_edit.setEnabled(n == 1)
        if n >= 2:
            self._bulk_count_lbl.setText(f"{n} rows selected")
            self._bulk_bar.show()
        else:
            self._bulk_bar.hide()

    def _bulk_set_status(self, new_status: str) -> None:
        rows = self._table.selectionModel().selectedRows()
        if not rows:
            return
        requests = [
            self._model.get_request(idx.row(), self._proxy)
            for idx in rows
        ]
        requests = [r for r in requests if r is not None]
        if not requests:
            return
        from PySide6.QtWidgets import QMessageBox
        reply = QMessageBox.question(
            self, "Bulk Update",
            f"Set {len(requests)} request(s) to '{new_status}'?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
        )
        if reply != QMessageBox.StandardButton.Yes:
            return
        for req in requests:
            old = req.status
            req.status = new_status
            self._db.save_request(req, {"status": (old, new_status)})
        self._table.clearSelection()
        self.refresh()

    def _on_context_menu(self, pos) -> None:
        from PySide6.QtWidgets import QMenu
        from core.models import STATUSES
        selected_rows = self._table.selectionModel().selectedRows()
        # Multi-row: show bulk menu
        if len(selected_rows) >= 2:
            menu = QMenu(self)
            for s in STATUSES:
                action = menu.addAction(f"Set {len(selected_rows)} rows → {s}")
                action.setData(s)
            chosen = menu.exec(self._table.viewport().mapToGlobal(pos))
            if chosen:
                self._bulk_set_status(chosen.data())
            return
        # Single row: show per-record menu
        idx = self._table.indexAt(pos)
        if not idx.isValid():
            return
        req = self._model.get_request(idx.row(), self._proxy)
        if not req:
            return
        menu = QMenu(self)
        menu.addAction("✏  Quick Edit fields…").setData(("quick_edit", req))
        menu.addSeparator()
        for s in STATUSES:
            if s != (req.status or "").strip():
                action = menu.addAction(f"Set status → {s}")
                action.setData(("status", req, s))
        chosen = menu.exec(self._table.viewport().mapToGlobal(pos))
        if not chosen:
            return
        payload = chosen.data()
        if payload[0] == "quick_edit":
            self._quick_edit(payload[1])
        elif payload[0] == "status":
            _, req_obj, new_status = payload
            old = req_obj.status
            req_obj.status = new_status
            self._db.save_request(req_obj, {"status": (old, new_status)})
            self.refresh()

    def _edit_selected(self) -> None:
        rows = self._table.selectionModel().selectedRows()
        if len(rows) != 1:
            return
        req = self._model.get_request(rows[0].row(), self._proxy)
        if req:
            self._quick_edit(req)

    def _quick_edit(self, req) -> None:
        from ui.dialogs.quick_edit_dialog import QuickEditDialog
        dlg = QuickEditDialog(req, self._db, parent=self)
        if dlg.exec():
            self.refresh()

    def _open_repair(self) -> None:
        from ui.dialogs.repair_dialog import RepairDialog
        dlg = RepairDialog(self._db, parent=self)
        dlg.exec()
        self.refresh()

    def _export_csv(self) -> None:
        import csv
        from PySide6.QtWidgets import QFileDialog
        path, _ = QFileDialog.getSaveFileName(
            self, "Export CSV", "", "CSV files (*.csv)")
        if not path:
            return
        rows = self._db.list_requests(limit=10000)
        with open(path, "w", newline="", encoding="utf-8") as f:
            w = csv.writer(f)
            w.writerow([
                "id", "req_type", "req_num", "full_name", "emp_email",
                "short_id", "emp_num", "role", "req_email", "app_name",
                "ia_action", "ia_codes", "notes", "status",
                "created_at", "closed_at", "due_date",
            ])
            for r in rows:
                w.writerow([
                    r.id, r.req_type, r.req_num, r.full_name, r.emp_email,
                    r.short_id, r.emp_num, r.role, r.req_email, r.app_name,
                    r.ia_action, r.ia_codes, r.notes, r.status,
                    r.created_at, r.closed_at, r.due_date,
                ])
        from PySide6.QtWidgets import QMessageBox
        QMessageBox.information(
            self, "Export", f"Exported {len(rows)} record(s) to:\n{path}")

    def _backup_db(self) -> None:
        import shutil
        from datetime import datetime
        from PySide6.QtWidgets import QFileDialog, QMessageBox
        folder = QFileDialog.getExistingDirectory(
            self, "Select Backup Folder")
        if not folder:
            return
        ts   = datetime.now().strftime("%Y%m%d_%H%M%S")
        dest = f"{folder}/requests_db_backup_{ts}.sqlite"
        try:
            shutil.copyfile(self._db._path, dest)
            QMessageBox.information(
                self, "Backup", f"Database backed up to:\n{dest}")
        except OSError as e:
            QMessageBox.critical(self, "Backup failed", str(e))
