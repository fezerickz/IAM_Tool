from __future__ import annotations

import re

from datetime import datetime

from PySide6.QtCore import QTimer, Qt
from PySide6.QtWidgets import (
    QApplication, QHBoxLayout, QLabel, QMainWindow,
    QStackedWidget, QVBoxLayout, QWidget,
)

from core.backup import rotate as backup_rotate
from core.database import Database
from core.settings import Settings
from styles.sheet import build as build_qss
from styles._tokens import TOKENS
from ui.sidebar import Sidebar
from ui.views.form_view import FormView
from ui.views.reports_view import ReportsView
from ui.views.formatter_view import FormatterView
from ui.widgets.toast import Toast


_VIEW_IDS = ("form", "reports", "formatter")


class MainWindow(QMainWindow):
    def __init__(self, db: Database, settings: Settings) -> None:
        super().__init__()
        self._db       = db
        self._settings = settings
        self.setWindowTitle("IT Access Manager Pro")
        self.setMinimumSize(600, 500)
        self._sidebar_auto_collapsed = False  # tracks auto-collapse state

        self._build_ui()
        self._restore_geometry()
        self._apply_theme(settings.theme, animate=False)
        self._refresh_autocomplete()

        # Trigger a KPI refresh 200 ms after startup (non-blocking)
        QTimer.singleShot(200, self._reports.refresh)

    # ──────────────────────────────────────────────────────────────────────────
    #  UI construction
    # ──────────────────────────────────────────────────────────────────────────

    def _build_ui(self) -> None:
        central = QWidget()
        self.setCentralWidget(central)
        layout = QHBoxLayout(central)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        # Sidebar
        self._sidebar = Sidebar()
        self._sidebar.view_requested.connect(self._switch_view)
        self._sidebar.connect_theme(self._toggle_theme)
        layout.addWidget(self._sidebar)

        # Right panel: clock bar + stacked views
        right = QWidget()
        right_lay = QVBoxLayout(right)
        right_lay.setContentsMargins(0, 0, 0, 0)
        right_lay.setSpacing(0)
        layout.addWidget(right, 1)

        # Clock bar
        clock_bar = QWidget()
        clock_bar.setObjectName("ClockBar")
        clock_bar.setFixedHeight(28)
        cbl = QHBoxLayout(clock_bar)
        cbl.setContentsMargins(8, 0, 12, 0)
        cbl.addStretch()
        self._clock_lbl = QLabel()
        self._clock_lbl.setObjectName("ClockLabel")
        cbl.addWidget(self._clock_lbl)
        right_lay.addWidget(clock_bar)

        # Stacked views
        self._stack = QStackedWidget()
        right_lay.addWidget(self._stack, 1)

        # Live clock — tick every second
        self._clock_timer = QTimer(self)
        self._clock_timer.setInterval(1000)
        self._clock_timer.timeout.connect(self._tick_clock)
        self._clock_timer.start()
        self._tick_clock()

        self._form      = FormView(self._db)
        self._reports   = ReportsView(self._db)
        self._formatter = FormatterView()

        self._stack.addWidget(self._form)       # index 0
        self._stack.addWidget(self._reports)    # index 1
        self._stack.addWidget(self._formatter)  # index 2

        # Connections
        self._form.request_saved.connect(self._on_request_saved)
        self._form.email_requested.connect(self._open_email_dialog)
        self._form.access_emails_requested.connect(self._open_access_emails)
        self._reports.open_request_requested.connect(self._open_request_in_form)
        self._formatter.send_to_form.connect(self._send_formatter_to_form)

        # Toast (overlaid on the central widget)
        self._toast = Toast(central)

        # Restore last active view
        active = self._settings.active_view
        if active in _VIEW_IDS:
            self._switch_view(active, save=False)
        else:
            self._switch_view("form", save=False)

    # ──────────────────────────────────────────────────────────────────────────
    #  View switching
    # ──────────────────────────────────────────────────────────────────────────

    def _tick_clock(self) -> None:
        self._clock_lbl.setText(
            datetime.now().strftime("%A %d %B   %H:%M:%S"))

    def _switch_view(self, view_id: str, save: bool = True) -> None:
        idx = {"form": 0, "reports": 1, "formatter": 2}.get(view_id, 0)
        self._stack.setCurrentIndex(idx)
        self._sidebar.set_active(view_id)
        if save:
            self._settings.active_view = view_id
            self._settings.save()

    # ──────────────────────────────────────────────────────────────────────────
    #  Theme
    # ──────────────────────────────────────────────────────────────────────────

    def _toggle_theme(self) -> None:
        new_theme = "light" if self._settings.theme == "dark" else "dark"
        self._apply_theme(new_theme)

    def _apply_theme(self, theme: str, animate: bool = True) -> None:
        self._settings.theme = theme
        self._settings.save()
        QApplication.instance().setStyleSheet(build_qss(theme))
        self._sidebar.update_theme_icon(is_dark=(theme == "dark"))
        tokens = TOKENS[theme]
        self._form.apply_token_colors(tokens)
        self._reports.set_theme(theme)

    # ──────────────────────────────────────────────────────────────────────────
    #  Request saved callback
    # ──────────────────────────────────────────────────────────────────────────

    def _on_request_saved(self) -> None:
        self._reports.refresh()
        self._refresh_autocomplete()

    # ──────────────────────────────────────────────────────────────────────────
    #  Email dialog
    # ──────────────────────────────────────────────────────────────────────────

    def _open_email_dialog(self, req) -> None:
        from ui.dialogs.email_dialog import EmailDialog
        dlg = EmailDialog(
            req, self._db,
            default_from=self._settings.email_from,
            parent=self,
        )
        if dlg.exec():
            from_addr = dlg.get_from_address()
            if from_addr:
                self._settings.email_from = from_addr
                self._settings.save()

    def _open_access_emails(self, req) -> None:
        """Two-step access email flow: UserID email then Password email."""
        from ui.dialogs.email_dialog import EmailDialog
        from PySide6.QtWidgets import QMessageBox

        by_name   = {t.name: t for t in self._db.list_email_templates()}
        tmpl_uid  = by_name.get("Access Granted – UserID")
        tmpl_pwd  = by_name.get("Access Granted – Password")

        missing = []
        if not tmpl_uid:
            missing.append('"Access Granted – UserID"')
        if not tmpl_pwd:
            missing.append('"Access Granted – Password"')
        if missing:
            QMessageBox.warning(
                self, "Templates Not Found",
                f"Could not find email template(s): {', '.join(missing)}.\n\n"
                "Create them via the Emails button in Form Manager.")
            return

        # Step 1 — UserID email (To: employee, CC: requestor)
        dlg1 = EmailDialog(
            req, self._db,
            default_from=self._settings.email_from,
            template=tmpl_uid,
            parent=self,
        )
        if not dlg1.exec():
            return
        from_addr = dlg1.get_from_address()
        if from_addr:
            self._settings.email_from = from_addr
            self._settings.save()

        # Step 2 — Password email (To: employee only, CC disabled)
        dlg2 = EmailDialog(
            req, self._db,
            default_from=self._settings.email_from,
            template=tmpl_pwd,
            employee_only=True,
            parent=self,
        )
        if dlg2.exec():
            from_addr2 = dlg2.get_from_address()
            if from_addr2:
                self._settings.email_from = from_addr2
                self._settings.save()

    # ──────────────────────────────────────────────────────────────────────────
    #  Load request in form from reports double-click
    # ──────────────────────────────────────────────────────────────────────────

    def _open_request_in_form(self, req) -> None:
        self._switch_view("form")
        self._form.load_request(req)

    # ──────────────────────────────────────────────────────────────────────────
    #  Formatter → Form
    # ──────────────────────────────────────────────────────────────────────────

    def _send_formatter_to_form(self, text: str) -> None:
        self._switch_view("form")
        existing = self._form._ia_editor.toPlainText().strip()
        if existing:
            self._form._ia_editor.appendPlainText("\n" + text)
        else:
            self._form._ia_editor.setPlainText(text)
        self._form._ia_editor.setFocus()
        self._toast.show_message(
            "Codes applied to Form Manager", Toast.SUCCESS)

    # ──────────────────────────────────────────────────────────────────────────
    #  Autocomplete
    # ──────────────────────────────────────────────────────────────────────────

    def _refresh_autocomplete(self) -> None:
        cache = self._db.autocomplete_data()
        self._form.refresh_autocomplete(cache)

    # ──────────────────────────────────────────────────────────────────────────
    #  Keyboard shortcuts
    # ──────────────────────────────────────────────────────────────────────────

    def keyPressEvent(self, event) -> None:
        mods = event.modifiers()
        key  = event.key()
        ctrl = Qt.KeyboardModifier.ControlModifier

        if mods & ctrl:
            if key == Qt.Key.Key_N:
                self._switch_view("form")
                self._form.clear_form()
                return
            if key == Qt.Key.Key_S:
                if self._stack.currentIndex() == 0:
                    self._form.save_request()
                    return
            if key == Qt.Key.Key_F:
                self._switch_view("reports")
                self._reports._filter_val.setFocus()
                return
            if key == Qt.Key.Key_E:
                if self._stack.currentIndex() == 0:
                    self._form._on_email()
                    return
            if key == Qt.Key.Key_I:
                self._open_import_dialog()
                return

        super().keyPressEvent(event)

    # ──────────────────────────────────────────────────────────────────────────
    #  Import dialog
    # ──────────────────────────────────────────────────────────────────────────

    def _open_import_dialog(self) -> None:
        from ui.dialogs.import_dialog import ImportDialog
        dlg = ImportDialog(
            self._db,
            last_path=self._settings.get("last_import_path", ""),
            parent=self,
        )
        dlg.exec()
        last = dlg.get_last_path()
        if last:
            self._settings.set("last_import_path", last)
            self._settings.save()
        self._reports.refresh()
        self._refresh_autocomplete()
        self._toast.show_message("Import complete", Toast.SUCCESS)

    # ──────────────────────────────────────────────────────────────────────────
    #  Geometry save / restore
    # ──────────────────────────────────────────────────────────────────────────

    def _restore_geometry(self) -> None:
        geo = self._settings.geometry
        if geo:
            try:
                w, h = map(int, geo.split("x"))
                self.resize(w, h)
            except ValueError:
                self.resize(1100, 820)

        pos = self._settings.window_pos
        if pos and len(pos) == 2:
            self.move(pos[0], pos[1])

        self._sidebar.set_expanded(self._settings.sidebar_expanded)

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        w = event.size().width()
        # Below 700 px: auto-collapse the sidebar to free space.
        # Above 800 px: restore it if we were the ones who collapsed it.
        if w < 700 and self._sidebar._expanded:
            self._sidebar._collapse()
            self._sidebar_auto_collapsed = True
        elif w >= 800 and self._sidebar_auto_collapsed:
            self._sidebar._expand()
            self._sidebar_auto_collapsed = False

    def closeEvent(self, event) -> None:
        geo = self.size()
        self._settings.geometry = f"{geo.width()}x{geo.height()}"
        p = self.pos()
        self._settings.window_pos = [p.x(), p.y()]
        self._settings.sidebar_expanded = self._sidebar._expanded
        self._settings.save()
        self._db.close()
        super().closeEvent(event)
