from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QFrame, QHBoxLayout, QLabel, QVBoxLayout, QWidget


class _KpiTile(QWidget):
    def __init__(self, label: str, parent=None) -> None:
        super().__init__(parent)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(20, 10, 20, 10)
        lay.setSpacing(2)

        self._val = QLabel("—")
        self._val.setObjectName("KpiValue")
        self._val.setAlignment(Qt.AlignmentFlag.AlignCenter)

        self._lbl = QLabel(label)
        self._lbl.setObjectName("KpiLabel")
        self._lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)

        lay.addWidget(self._val)
        lay.addWidget(self._lbl)

    def set_value(self, text: str, is_overdue: bool = False) -> None:
        self._val.setText(text)
        self._val.setObjectName("KpiOverdue" if is_overdue else "KpiValue")
        self._val.style().unpolish(self._val)
        self._val.style().polish(self._val)


class KpiStrip(QFrame):
    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setObjectName("KpiStrip")
        self.setFixedHeight(74)

        lay = QHBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(0)

        self._today   = _KpiTile("Closed Today")
        self._week    = _KpiTile("This Week")
        self._avg     = _KpiTile("Avg Resolution")
        self._overdue = _KpiTile("Overdue")

        for i, tile in enumerate((self._today, self._week,
                                   self._avg, self._overdue)):
            lay.addWidget(tile, 1)
            if i < 3:
                sep = QFrame()
                sep.setFrameShape(QFrame.Shape.VLine)
                sep.setObjectName("SectionSep")
                sep.setFixedWidth(1)
                lay.addWidget(sep)

    def refresh(self, data: dict) -> None:
        self._today.set_value(str(data.get("today", "—")))
        self._week.set_value(str(data.get("week", "—")))
        self._avg.set_value(str(data.get("avg", "—")))
        od = data.get("overdue", 0)
        self._overdue.set_value(str(od), is_overdue=od > 0)
