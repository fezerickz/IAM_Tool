from __future__ import annotations

import re

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QComboBox, QFrame, QGridLayout, QHBoxLayout, QLabel,
    QPushButton, QVBoxLayout, QWidget,
)

from ui.widgets.ia_editor import IaEditor


_TEMPLATES = [
    "FIGP & RRGP",
    "FIGP only",
    "RRGP only",
    "FIBR & RRBR",
    "FIBR only",
    "RRBR only",
]


class FormatterView(QWidget):
    """IA Code Formatter / Data Group Generator."""

    send_to_form = Signal(str)  # generated text → FormView ia_codes

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self._build_ui()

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
        hlay.addWidget(QLabel("IA Code Formatter", objectName="ViewTitle"))
        lay.addWidget(header)

        content = QWidget()
        clay = QVBoxLayout(content)
        clay.setContentsMargins(24, 20, 24, 24)
        clay.setSpacing(16)
        lay.addWidget(content, 1)

        # Card
        card = QFrame()
        card.setObjectName("Card")
        grid = QGridLayout(card)
        grid.setContentsMargins(20, 20, 20, 20)
        grid.setHorizontalSpacing(12)
        grid.setVerticalSpacing(10)
        grid.setColumnStretch(1, 1)
        clay.addWidget(card)
        clay.addStretch()

        def lbl(text):
            l = QLabel(text)
            l.setObjectName("FieldLabel")
            l.setAlignment(Qt.AlignmentFlag.AlignRight |
                           Qt.AlignmentFlag.AlignVCenter)
            l.setFixedWidth(200)
            return l

        from ui.widgets.ghost_entry import GhostEntry
        row = 0

        # First name
        grid.addWidget(lbl("First Name"), row, 0)
        self._fname = GhostEntry()
        self._fname.textEdited.connect(self._on_name_change)
        grid.addWidget(self._fname, row, 1)
        row += 1

        # Last name
        grid.addWidget(lbl("Last Name"), row, 0)
        self._lname = GhostEntry()
        self._lname.textEdited.connect(self._on_name_change)
        grid.addWidget(self._lname, row, 1)
        row += 1

        # Username preview
        grid.addWidget(lbl("Username Preview"), row, 0)
        self._username = GhostEntry()
        self._username.setReadOnly(True)
        self._username.setObjectName("username_preview")
        grid.addWidget(self._username, row, 1)
        row += 1

        # IA Codes input
        grid.addWidget(
            lbl("IA Codes\n(comma / newline separated)"), row, 0,
            alignment=Qt.AlignmentFlag.AlignRight |
                      Qt.AlignmentFlag.AlignTop)
        self._ia_input = IaEditor()
        self._ia_input.setFixedHeight(90)
        self._ia_input.changed.connect(self._on_ia_change)
        grid.addWidget(self._ia_input, row, 1)
        row += 1

        # Template
        grid.addWidget(lbl("Data Group Template"), row, 0)
        self._tmpl_combo = QComboBox()
        self._tmpl_combo.addItems(_TEMPLATES)
        self._tmpl_combo.currentTextChanged.connect(self._update_preview)
        grid.addWidget(self._tmpl_combo, row, 1)
        row += 1

        # Live formula preview
        grid.addWidget(lbl("Formula Preview"), row, 0)
        self._preview_lbl = QLabel("—")
        self._preview_lbl.setObjectName("FieldLabel")
        grid.addWidget(self._preview_lbl, row, 1)
        row += 1

        # Buttons
        btn_row = QWidget()
        blay = QHBoxLayout(btn_row)
        blay.setContentsMargins(0, 0, 0, 0)
        blay.setSpacing(8)
        grid.addWidget(btn_row, row, 1)
        row += 1

        btn_gen = QPushButton("⚙  Generate")
        btn_gen.clicked.connect(self._generate)
        blay.addWidget(btn_gen)

        btn_apply = QPushButton("→  Apply to Form")
        btn_apply.setObjectName("SecBtn")
        btn_apply.clicked.connect(self._apply_to_form)
        blay.addWidget(btn_apply)

        btn_clear = QPushButton("⊗  Clear")
        btn_clear.setObjectName("SecBtn")
        btn_clear.clicked.connect(self._clear)
        blay.addWidget(btn_clear)
        blay.addStretch()

        # Output
        grid.addWidget(
            lbl("Generated Result"), row, 0,
            alignment=Qt.AlignmentFlag.AlignRight |
                      Qt.AlignmentFlag.AlignTop)
        self._output = IaEditor()
        self._output.setFixedHeight(130)
        grid.addWidget(self._output, row, 1)

    # ── Slots ─────────────────────────────────────────────────────────────────

    def _on_name_change(self, _=None) -> None:
        self._update_username()
        self._update_preview()

    def _on_ia_change(self) -> None:
        self._update_preview()

    def _update_username(self) -> None:
        fn = self._fname.text().strip().upper()
        ln = self._lname.text().strip().upper()
        if fn and ln:
            u1 = ln[:6] + fn[:1]
            u2 = ln[:6] + fn[:2] if len(fn) >= 2 else ""
            result = f"{u1}, {u2}" if u2 else u1
        else:
            result = ""
        self._username.setText(result)

    def _update_preview(self) -> None:
        fn    = self._fname.text().strip().upper()
        ln    = self._lname.text().strip().upper()
        ia    = self._ia_input.toPlainText().strip()
        tmpl  = self._tmpl_combo.currentText()
        codes = [c.strip() for c in re.split(r"[,\n]", ia) if c.strip()]
        is_gp = "FIGP" in tmpl or "RRGP" in tmpl

        if not codes:
            self._preview_lbl.setText("—")
            return

        if is_gp:
            l1   = ln[0] if ln else "?"
            f1   = fn[0] if fn else "?"
            c2   = codes[0][:2] if len(codes[0]) >= 2 else "??"
            parts = []
            if "FIGP" in tmpl: parts.append(f"FIGP{l1}{f1}{c2}")
            if "RRGP" in tmpl: parts.append(f"RRGP{l1}{f1}{c2}")
            suffix = f"  (+{len(codes)-1} more)" if len(codes) > 1 else ""
            self._preview_lbl.setText(", ".join(parts) + suffix if parts else "—")
        else:
            c2 = codes[0][:2] if len(codes[0]) >= 2 else "??"
            parts = []
            if "FIBR" in tmpl: parts.append(f"FIBR{c2}??")
            if "RRBR" in tmpl: parts.append(f"RRBR{c2}??")
            suffix = f"  (+{len(codes)-1} more)" if len(codes) > 1 else ""
            self._preview_lbl.setText(", ".join(parts) + suffix if parts else "—")

    def _generate(self) -> None:
        fn    = self._fname.text().strip().upper()
        ln    = self._lname.text().strip().upper()
        ia    = self._ia_input.toPlainText().strip()
        tmpl  = self._tmpl_combo.currentText()
        is_gp = "FIGP" in tmpl or "RRGP" in tmpl

        codes = [c.strip() for c in re.split(r"[,\n]", ia) if c.strip()]
        if not codes:
            return

        if is_gp and (not fn or not ln):
            from PySide6.QtWidgets import QMessageBox
            QMessageBox.warning(
                self, "Missing Info",
                "First and Last Name are required for FIGP/RRGP templates.")
            return

        initials = (ln[0] + fn[0]) if is_gp else ""
        results  = []
        for code in codes:
            if len(code) < 2:
                continue
            sfx = code[:2]
            if is_gp:
                if "FIGP" in tmpl: results.append(f"FIGP{initials}{sfx}")
                if "RRGP" in tmpl: results.append(f"RRGP{initials}{sfx}")
            else:
                if "FIBR" in tmpl: results.append(f"FIBR{sfx}??")
                if "RRBR" in tmpl: results.append(f"RRBR{sfx}??")

        final = list(dict.fromkeys(results))
        self._output.setPlainText("\n".join(final))

    def _apply_to_form(self) -> None:
        text = self._output.toPlainText().strip()
        if text:
            self.send_to_form.emit(text)

    def _clear(self) -> None:
        self._fname.clear()
        self._lname.clear()
        self._username.clear()
        self._ia_input.clear()
        self._output.clear()
        self._preview_lbl.setText("—")
