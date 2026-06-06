from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QAbstractItemView, QDialog, QHBoxLayout, QLabel,
    QMessageBox, QPushButton, QSplitter, QTableWidget,
    QTableWidgetItem, QVBoxLayout, QWidget,
)

from core.database import Database


class RepairDialog(QDialog):
    """Scan the database for inconsistent records and offer one-click fixes.

    Top panel  — summary counts
    Main table — one row per affected request, showing the detected issues
                 and the auto-suggested fix (if available)
    Buttons    — Fix Selected, Fix All (auto-fixable), Refresh
    """

    def __init__(self, db: Database, parent=None) -> None:
        super().__init__(parent)
        self._db    = db
        self._items: list[dict] = []
        self.setWindowTitle("Data Repair Tool")
        self.setMinimumSize(860, 520)
        self.resize(980, 600)
        self._build_ui()
        self._scan()

    # ──────────────────────────────────────────────────────────────────────────

    def _build_ui(self) -> None:
        lay = QVBoxLayout(self)
        lay.setContentsMargins(16, 16, 16, 12)
        lay.setSpacing(10)

        # Description
        lay.addWidget(QLabel(
            "Scans every request for data quality issues. "
            "Green rows can be auto-fixed. Select rows and click Fix Selected, "
            "or use Fix All to apply every auto-fix at once.",
            objectName="FieldLabel"))

        # Summary bar
        self._summary = QLabel("")
        self._summary.setObjectName("FieldLabel")
        lay.addWidget(self._summary)

        # Table
        self._table = QTableWidget(0, 5)
        self._table.setHorizontalHeaderLabels(
            ["Req #", "Status", "Full Name", "App Name", "Issues detected"])
        self._table.setSelectionBehavior(
            QAbstractItemView.SelectionBehavior.SelectRows)
        self._table.setEditTriggers(
            QAbstractItemView.EditTrigger.NoEditTriggers)
        self._table.verticalHeader().setVisible(False)
        self._table.setAlternatingRowColors(True)
        self._table.setShowGrid(False)
        hdr = self._table.horizontalHeader()
        hdr.setStretchLastSection(True)
        for i, w in enumerate((110, 100, 160, 160)):
            self._table.setColumnWidth(i, w)
        lay.addWidget(self._table, 1)

        # Button row
        btn_row = QWidget()
        blay = QHBoxLayout(btn_row)
        blay.setContentsMargins(0, 0, 0, 0)
        blay.setSpacing(8)

        btn_fix_sel = QPushButton("Fix Selected")
        btn_fix_sel.setToolTip("Apply auto-fix to selected rows")
        btn_fix_sel.clicked.connect(self._fix_selected)
        blay.addWidget(btn_fix_sel)

        self._btn_edit_sel = QPushButton("✏ Edit Selected")
        self._btn_edit_sel.setObjectName("SecBtn")
        self._btn_edit_sel.setToolTip(
            "Manually edit all fields of the selected record "
            "(use this for empty Employee Name or App Name)")
        self._btn_edit_sel.setEnabled(False)
        self._btn_edit_sel.clicked.connect(self._edit_selected)
        blay.addWidget(self._btn_edit_sel)

        btn_fix_all = QPushButton("Fix All Auto-fixable")
        btn_fix_all.setObjectName("SuccessBtn")
        btn_fix_all.clicked.connect(self._fix_all)
        blay.addWidget(btn_fix_all)

        btn_refresh = QPushButton("Re-scan")
        btn_refresh.setObjectName("SecBtn")
        btn_refresh.clicked.connect(self._scan)
        blay.addWidget(btn_refresh)

        blay.addStretch()

        btn_close = QPushButton("Close")
        btn_close.setObjectName("SecBtn")
        btn_close.clicked.connect(self.accept)
        blay.addWidget(btn_close)

        self._table.selectionModel().selectionChanged.connect(
            self._on_selection_changed)

        lay.addWidget(btn_row)

    # ── Scan ──────────────────────────────────────────────────────────────────

    def _scan(self) -> None:
        self._items = self._db.find_inconsistencies()
        self._table.setRowCount(0)

        auto_fixable = sum(1 for i in self._items if i["fixes"])

        for item in self._items:
            req    = item["request"]
            issues = item["issues"]
            fixes  = item["fixes"]
            row    = self._table.rowCount()
            self._table.insertRow(row)

            # Store the item index in the first cell's user data
            cell0 = QTableWidgetItem(req.req_num or "(no #)")
            cell0.setData(Qt.ItemDataRole.UserRole, self._items.index(item))
            self._table.setItem(row, 0, cell0)
            self._table.setItem(row, 1, QTableWidgetItem(req.status or ""))
            self._table.setItem(row, 2, QTableWidgetItem(req.full_name or ""))
            self._table.setItem(row, 3, QTableWidgetItem(req.app_name or ""))

            issue_text = " | ".join(desc for _, desc in issues)
            cell4 = QTableWidgetItem(issue_text)
            self._table.setItem(row, 4, cell4)

            # Green tint for auto-fixable rows
            if fixes:
                for col in range(5):
                    it = self._table.item(row, col)
                    if it:
                        it.setBackground(
                            __import__("PySide6.QtGui", fromlist=["QColor"])
                            .QColor(30, 80, 30))
                        it.setForeground(
                            __import__("PySide6.QtGui", fromlist=["QColor"])
                            .QColor(150, 230, 150))

        total = len(self._items)
        if total == 0:
            self._summary.setText("  No issues found — database looks clean.")
        else:
            self._summary.setText(
                f"  Found {total} record(s) with issues. "
                f"{auto_fixable} can be auto-fixed.")

    # ── Selection ─────────────────────────────────────────────────────────────

    def _on_selection_changed(self) -> None:
        self._btn_edit_sel.setEnabled(
            len(self._table.selectionModel().selectedRows()) == 1)

    # ── Edit (manual) ─────────────────────────────────────────────────────────

    def _edit_selected(self) -> None:
        selected = self._table.selectionModel().selectedRows()
        if len(selected) != 1:
            return
        item_idx = self._table.item(selected[0].row(), 0).data(
            Qt.ItemDataRole.UserRole)
        item = self._items[item_idx]
        from ui.dialogs.quick_edit_dialog import QuickEditDialog
        dlg = QuickEditDialog(item["request"], self._db, parent=self)
        if dlg.exec():
            self._scan()

    # ── Fix actions ───────────────────────────────────────────────────────────

    def _fix_selected(self) -> None:
        selected = self._table.selectionModel().selectedRows()
        if not selected:
            QMessageBox.information(self, "No selection",
                                    "Select one or more rows to fix.")
            return
        fixed = 0
        for idx in selected:
            item_idx = self._table.item(idx.row(), 0).data(
                Qt.ItemDataRole.UserRole)
            item = self._items[item_idx]
            if item["fixes"]:
                self._db.repair_record(item["request"].id, item["fixes"])
                fixed += 1
        QMessageBox.information(
            self, "Done",
            f"Applied auto-fixes to {fixed} record(s).\n"
            f"{len(selected) - fixed} selected row(s) had no auto-fix available.")
        self._scan()

    def _fix_all(self) -> None:
        auto = sum(1 for i in self._items if i["fixes"])
        if auto == 0:
            QMessageBox.information(self, "Nothing to fix",
                                    "No auto-fixable issues found.")
            return
        reply = QMessageBox.question(
            self, "Fix All",
            f"Apply auto-fixes to {auto} record(s)?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No)
        if reply != QMessageBox.StandardButton.Yes:
            return
        fixed = self._db.repair_all_auto()
        QMessageBox.information(self, "Done",
                                f"Fixed {fixed} record(s). Re-scanning…")
        self._scan()
