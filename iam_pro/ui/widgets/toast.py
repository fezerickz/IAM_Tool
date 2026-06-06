from __future__ import annotations

from PySide6.QtCore import QPropertyAnimation, QRect, QTimer, Qt
from PySide6.QtWidgets import QHBoxLayout, QLabel, QWidget


class Toast(QWidget):
    """Slide-in notification that appears bottom-right of the parent window."""

    SUCCESS = "✓"
    WARNING = "⚠"
    ERROR   = "✕"
    INFO    = "ℹ"

    def __init__(self, parent: QWidget) -> None:
        super().__init__(parent, Qt.WindowType.SubWindow)
        self.setObjectName("Toast")
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, False)
        self.setFixedHeight(44)
        self.setMinimumWidth(200)
        self.setMaximumWidth(480)

        layout = QHBoxLayout(self)
        layout.setContentsMargins(12, 0, 12, 0)
        layout.setSpacing(8)

        self._icon = QLabel()
        self._icon.setObjectName("ToastMsg")
        self._icon.setFixedWidth(18)
        layout.addWidget(self._icon)

        self._msg = QLabel()
        self._msg.setObjectName("ToastMsg")
        self._msg.setWordWrap(False)
        layout.addWidget(self._msg, 1)

        self._anim  = QPropertyAnimation(self, b"geometry")
        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.timeout.connect(self._hide)

        self.hide()

    def show_message(self, text: str, kind: str = INFO, duration: int = 2500) -> None:
        self._icon.setText(kind)
        self._msg.setText(text)
        self.adjustSize()
        self._position()
        self._timer.stop()
        self._timer.start(duration)
        self.show()
        self.raise_()

    def _position(self) -> None:
        if not self.parent():
            return
        pw = self.parent().width()
        ph = self.parent().height()
        w  = min(self.sizeHint().width() + 24, 480)
        self.setFixedWidth(w)
        x  = pw - w - 16
        start_y = ph
        end_y   = ph - 44 - 16
        self._anim.stop()
        self._anim.setDuration(200)
        self._anim.setStartValue(QRect(x, start_y, w, 44))
        self._anim.setEndValue(QRect(x, end_y, w, 44))
        self._anim.start()

    def _hide(self) -> None:
        if not self.parent():
            self.hide()
            return
        pw = self.parent().width()
        ph = self.parent().height()
        w  = self.width()
        x  = pw - w - 16
        self._anim.stop()
        self._anim.setDuration(180)
        self._anim.setStartValue(QRect(x, ph - 44 - 16, w, 44))
        self._anim.setEndValue(QRect(x, ph, w, 44))
        self._anim.finished.connect(self.hide)
        self._anim.start()
