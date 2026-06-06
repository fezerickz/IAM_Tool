from __future__ import annotations

from PySide6.QtCore import Qt, QThread, Signal
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QAbstractItemView, QDialog, QFileDialog, QFrame,
    QHBoxLayout, QLabel, QMessageBox, QProgressBar,
    QPushButton, QStackedWidget, QTableWidget,
    QTableWidgetItem, QVBoxLayout, QWidget,
)

from core.database import Database


# ── Worker ─────────────────────────────────────────────────────────────────────

class _ImportWorker(QThread):
    finished = Signal(dict)

    def __init__(self, db: Database, path: str) -> None:
        super().__init__()
        self._db   = db
        self._path = path

    def run(self) -> None:
        self.finished.emit(self._db.import_from_legacy(self._path))


class _PreviewWorker(QThread):
    finished = Signal(dict)

    def __init__(self, db: Database, path: str) -> None:
        super().__init__()
        self._db   = db
        self._path = path

    def run(self) -> None:
        self.finished.emit(self._db.preview_import(self._path))


# ── Dialog ─────────────────────────────────────────────────────────────────────

class ImportDialog(QDialog):
    """Two-step legacy database import wizard.

    Step 1 — Preview:  Browse the old DB, click Preview.  A validation table
                        shows every record with its import status and any data
                        quality flags.  Green = will import, grey = skipped
                        (req_num already exists), orange = issues detected.

    Step 2 — Import:   Click Import to run the merge.  A progress bar shows
                        progress; a summary reports Imported / Skipped / Errors.
    """

    def __init__(self, db: Database, last_path: str = "",
                 parent=None) -> None:
        super().__init__(parent)
        self._db          = db
        self._last_path   = last_path
        self._worker      = None
        self._preview_data: dict = {}
        self.setWindowTitle("Import Legacy Database")
        self.setMinimumSize(860, 580)
        self.resize(960, 660)
        self._build_ui()

    # ── UI construction ───────────────────────────────────────────────────────

    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(20, 20, 20, 16)
        root.setSpacing(12)

        # ── File selector (always visible) ────────────────────────────────
        file_row = QWidget()
        flay = QHBoxLayout(file_row)
        flay.setContentsMargins(0, 0, 0, 0)
        flay.setSpacing(8)

        flay.addWidget(QLabel("Database file:", objectName="FieldLabel"))
        self._path_lbl = QLabel(self._last_path or "No file selected")
        self._path_lbl.setObjectName("FieldLabel")
        self._path_lbl.setWordWrap(True)
        flay.addWidget(self._path_lbl, 1)

        btn_browse = QPushButton("Browse…")
        btn_browse.setObjectName("SecBtn")
        btn_browse.setFixedWidth(90)
        btn_browse.clicked.connect(self._browse)
        flay.addWidget(btn_browse)

        self._btn_preview = QPushButton("Preview →")
        self._btn_preview.setEnabled(bool(self._last_path))
        self._btn_preview.clicked.connect(self._start_preview)
        flay.addWidget(self._btn_preview)

        root.addWidget(file_row)
        root.addWidget(_sep())

        # ── Stacked area: placeholder / preview table / result ─────────────
        self._stack = QStackedWidget()
        root.addWidget(self._stack, 1)

        # Page 0 — placeholder
        placeholder = QLabel(
            "Select a legacy requests_db.sqlite file above, then click Preview\n"
            "to validate its contents before importing.",
            objectName="FieldLabel")
        placeholder.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._stack.addWidget(placeholder)

        # Page 1 — loading spinner
        loading = QLabel("Loading preview…", objectName="FieldLabel")
        loading.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._stack.addWidget(loading)

        # Page 2 — preview table
        preview_page = QWidget()
        pvlay = QVBoxLayout(preview_page)
        pvlay.setContentsMargins(0, 0, 0, 0)
        pvlay.setSpacing(8)

        self._preview_summary = QLabel("", objectName="FieldLabel")
        pvlay.addWidget(self._preview_summary)

        self._legend = QLabel(
            "  Green = will be imported   "
            "  Grey = already exists (skipped)   "
            "  Orange = data quality warning",
            objectName="FieldLabel")
        pvlay.addWidget(self._legend)

        self._preview_table = QTableWidget(0, 6)
        self._preview_table.setHorizontalHeaderLabels(
            ["Req #", "Full Name", "App Name", "Status",
             "Date", "Issues"])
        self._preview_table.setEditTriggers(
            QAbstractItemView.EditTrigger.NoEditTriggers)
        self._preview_table.setSelectionBehavior(
            QAbstractItemView.SelectionBehavior.SelectRows)
        self._preview_table.verticalHeader().setVisible(False)
        self._preview_table.setAlternatingRowColors(False)
        self._preview_table.setShowGrid(False)
        hdr = self._preview_table.horizontalHeader()
        hdr.setStretchLastSection(True)
        for i, w in enumerate((110, 160, 150, 90, 120)):
            self._preview_table.setColumnWidth(i, w)
        pvlay.addWidget(self._preview_table, 1)

        self._stack.addWidget(preview_page)

        # ── Progress bar (visible during import) ──────────────────────────
        self._progress = QProgressBar()
        self._progress.setRange(0, 0)
        self._progress.hide()
        root.addWidget(self._progress)

        # ── Result label ──────────────────────────────────────────────────
        self._result_lbl = QLabel("")
        self._result_lbl.setObjectName("FieldLabel")
        self._result_lbl.setWordWrap(True)
        root.addWidget(self._result_lbl)

        # ── Bottom buttons ─────────────────────────────────────────────────
        btn_row = QWidget()
        blay = QHBoxLayout(btn_row)
        blay.setContentsMargins(0, 0, 0, 0)
        blay.setSpacing(8)
        blay.addStretch()

        self._btn_import = QPushButton("Import")
        self._btn_import.setEnabled(False)
        self._btn_import.setMinimumHeight(38)
        self._btn_import.clicked.connect(self._start_import)
        blay.addWidget(self._btn_import)

        btn_close = QPushButton("Close")
        btn_close.setObjectName("SecBtn")
        btn_close.setMinimumHeight(38)
        btn_close.clicked.connect(self.accept)
        blay.addWidget(btn_close)

        root.addWidget(btn_row)

    # ── Browse ─────────────────────────────────────────────────────────────────

    def _browse(self) -> None:
        path, _ = QFileDialog.getOpenFileName(
            self, "Select Legacy Database",
            self._last_path or "",
            "SQLite Database (*.sqlite *.db);;All Files (*)")
        if path:
            self._last_path = path
            self._path_lbl.setText(path)
            self._btn_preview.setEnabled(True)
            self._btn_import.setEnabled(False)
            self._result_lbl.setText("")
            self._stack.setCurrentIndex(0)

    # ── Preview ─────────────────────────────────────────────────────────────────

    def _start_preview(self) -> None:
        if not self._last_path:
            return
        self._btn_preview.setEnabled(False)
        self._btn_import.setEnabled(False)
        self._stack.setCurrentIndex(1)   # loading

        worker = _PreviewWorker(self._db, self._last_path)
        worker.finished.connect(self._on_preview_done)
        worker.finished.connect(worker.deleteLater)
        worker.start()
        self._preview_worker = worker  # keep reference

    def _on_preview_done(self, data: dict) -> None:
        self._btn_preview.setEnabled(True)
        if "error" in data:
            QMessageBox.critical(self, "Preview failed", data["error"])
            self._stack.setCurrentIndex(0)
            return

        self._preview_data = data
        self._populate_preview_table(data)
        self._stack.setCurrentIndex(2)
        self._btn_import.setEnabled(data.get("importable", 0) > 0)

    def _populate_preview_table(self, data: dict) -> None:
        rows     = data.get("rows", [])
        total    = data.get("total", 0)
        imp      = data.get("importable", 0)
        skipped  = data.get("skipped", 0)
        warnings = data.get("warnings", 0)

        self._preview_summary.setText(
            f"  {total} records found  |  "
            f"{imp} will be imported  |  "
            f"{skipped} already exist (skipped)  |  "
            f"{warnings} with data quality warnings")

        tbl = self._preview_table
        tbl.setRowCount(0)

        # Colour constants
        c_import  = QColor(30,  80,  30)   # dark green bg
        c_skip    = QColor(60,  60,  60)   # dark grey bg
        c_warn_bg = QColor(80,  50,   0)   # dark amber bg
        c_warn_fg = QColor(255, 200,  80)  # amber text

        for row_data in rows:
            r = tbl.rowCount()
            tbl.insertRow(r)

            will_import = row_data["will_import"]
            issues      = row_data["issues"]

            cells = [
                row_data["req_num"],
                row_data["full_name"],
                row_data["app_name"],
                row_data["status"],
                row_data["created_at"],
                " | ".join(issues) if issues else "",
            ]
            for col, text in enumerate(cells):
                item = QTableWidgetItem(text)
                if issues:
                    item.setBackground(c_warn_bg)
                    item.setForeground(c_warn_fg)
                elif will_import:
                    item.setBackground(c_import)
                    item.setForeground(QColor(160, 230, 160))
                else:
                    item.setBackground(c_skip)
                    item.setForeground(QColor(130, 130, 130))
                tbl.setItem(r, col, item)

    # ── Import ──────────────────────────────────────────────────────────────────

    def _start_import(self) -> None:
        if not self._last_path:
            return
        imp = self._preview_data.get("importable", 0)
        warn = self._preview_data.get("warnings", 0)

        msg = f"Import {imp} record(s)?"
        if warn:
            msg += (f"\n\n{warn} record(s) have data quality warnings "
                    "(empty fields, non-standard status, etc.). "
                    "They will still be imported — use the Repair tool "
                    "in Reports afterwards to fix them.")

        reply = QMessageBox.question(
            self, "Confirm Import", msg,
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No)
        if reply != QMessageBox.StandardButton.Yes:
            return

        self._btn_import.setEnabled(False)
        self._btn_preview.setEnabled(False)
        self._progress.show()
        self._result_lbl.setText("Importing…")

        self._worker = _ImportWorker(self._db, self._last_path)
        self._worker.finished.connect(self._on_import_done)
        self._worker.start()

    def _on_import_done(self, result: dict) -> None:
        self._progress.hide()
        self._btn_preview.setEnabled(True)
        imp  = result.get("imported", 0)
        skip = result.get("skipped",  0)
        err  = result.get("errors",   0)
        self._result_lbl.setText(
            f"Done  —  Imported: {imp}  |  Skipped: {skip}  |  Errors: {err}"
            + ("  (use Repair tool to fix any data issues)" if imp else ""))
        # Disable Import button — already done
        self._btn_import.setEnabled(False)

    def get_last_path(self) -> str:
        return self._last_path


def _sep() -> QFrame:
    f = QFrame()
    f.setObjectName("SectionSep")
    f.setFrameShape(QFrame.Shape.HLine)
    return f
