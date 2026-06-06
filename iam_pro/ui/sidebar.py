from __future__ import annotations

from PySide6.QtCore import QPropertyAnimation, QSize, Qt, Signal
from PySide6.QtWidgets import (
    QFrame, QPushButton, QSizePolicy, QSpacerItem,
    QToolTip, QVBoxLayout, QWidget,
)

_COLLAPSED_W = 52
_EXPANDED_W  = 180
_ANIM_MS     = 160

_NAV_ITEMS = [
    ("form",      "📋", "Form Manager"),
    ("reports",   "📊", "Reports & Data"),
    ("formatter", "🔧", "IA Formatter"),
]


class Sidebar(QWidget):
    """Collapsible icon sidebar.

    Emits ``view_requested(view_id)`` when a nav item is clicked.
    The toggle button (›/‹) expands / collapses the sidebar.
    """

    view_requested = Signal(str)

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setObjectName("Sidebar")
        self.setFixedWidth(_COLLAPSED_W)

        self._expanded   = False
        self._active_id  = "form"
        self._nav_btns:  dict[str, QPushButton] = {}
        self._lbl_btns:  dict[str, QPushButton] = {}

        layout = QVBoxLayout(self)
        layout.setContentsMargins(4, 8, 4, 8)
        layout.setSpacing(2)

        # ── Toggle button (top) ───────────────────────────────────────────
        self._toggle_btn = QPushButton("›")
        self._toggle_btn.setObjectName("ToggleBtn")
        self._toggle_btn.setFixedSize(36, 36)
        self._toggle_btn.setToolTip("Expand sidebar")
        self._toggle_btn.clicked.connect(self.toggle)
        layout.addWidget(self._toggle_btn,
                         alignment=Qt.AlignmentFlag.AlignRight)

        layout.addSpacing(8)

        # ── Nav items ─────────────────────────────────────────────────────
        for view_id, icon, label in _NAV_ITEMS:
            # icon-only button (collapsed state)
            btn = QPushButton(icon)
            btn.setObjectName("SidebarBtn")
            btn.setFixedSize(36, 36)
            btn.setToolTip(label)
            btn.clicked.connect(lambda _, v=view_id: self._on_nav(v))
            layout.addWidget(btn, alignment=Qt.AlignmentFlag.AlignHCenter)
            self._nav_btns[view_id] = btn

            # icon + label button (expanded state)
            lbtn = QPushButton(f"  {icon}  {label}")
            lbtn.setObjectName("SidebarLabelBtn")
            lbtn.setFixedHeight(40)
            lbtn.setSizePolicy(QSizePolicy.Policy.Expanding,
                               QSizePolicy.Policy.Fixed)
            lbtn.clicked.connect(lambda _, v=view_id: self._on_nav(v))
            lbtn.hide()
            layout.addWidget(lbtn)
            self._lbl_btns[view_id] = lbtn

        layout.addItem(QSpacerItem(0, 0, QSizePolicy.Policy.Minimum,
                                   QSizePolicy.Policy.Expanding))

        # ── Theme toggle (bottom) ─────────────────────────────────────────
        self._theme_icon_btn = QPushButton("🌙")
        self._theme_icon_btn.setObjectName("SidebarBtn")
        self._theme_icon_btn.setFixedSize(36, 36)
        self._theme_icon_btn.setToolTip("Switch theme")
        layout.addWidget(self._theme_icon_btn,
                         alignment=Qt.AlignmentFlag.AlignHCenter)

        self._theme_lbl_btn = QPushButton("  🌙  Switch Theme")
        self._theme_lbl_btn.setObjectName("SidebarLabelBtn")
        self._theme_lbl_btn.setFixedHeight(40)
        self._theme_lbl_btn.setSizePolicy(QSizePolicy.Policy.Expanding,
                                          QSizePolicy.Policy.Fixed)
        self._theme_lbl_btn.hide()
        layout.addWidget(self._theme_lbl_btn)

        self._anim = QPropertyAnimation(self, b"minimumWidth")
        self._anim.setDuration(_ANIM_MS)

        # Mark initial active
        self._set_active("form")

    # ── Public API ────────────────────────────────────────────────────────────

    def toggle(self) -> None:
        if self._expanded:
            self._collapse()
        else:
            self._expand()

    def set_expanded(self, expanded: bool) -> None:
        if expanded:
            self._expand(animate=False)
        else:
            self._collapse(animate=False)

    def set_active(self, view_id: str) -> None:
        self._set_active(view_id)

    def connect_theme(self, slot) -> None:
        self._theme_icon_btn.clicked.connect(slot)
        self._theme_lbl_btn.clicked.connect(slot)

    def update_theme_icon(self, is_dark: bool) -> None:
        icon = "☀" if is_dark else "🌙"
        self._theme_icon_btn.setText(icon)
        self._theme_lbl_btn.setText(f"  {icon}  Switch Theme")

    # ── Private ───────────────────────────────────────────────────────────────

    def _on_nav(self, view_id: str) -> None:
        self._set_active(view_id)
        self.view_requested.emit(view_id)

    def _set_active(self, view_id: str) -> None:
        self._active_id = view_id
        for vid, btn in self._nav_btns.items():
            btn.setProperty("active", vid == view_id)
            btn.style().unpolish(btn)
            btn.style().polish(btn)
        for vid, btn in self._lbl_btns.items():
            btn.setProperty("active", vid == view_id)
            btn.style().unpolish(btn)
            btn.style().polish(btn)

    def _expand(self, animate: bool = True) -> None:
        self._expanded = True
        self._toggle_btn.setText("‹")
        self._toggle_btn.setToolTip("Collapse sidebar")

        for btn in self._nav_btns.values():
            btn.hide()
        for btn in self._lbl_btns.values():
            btn.show()
        self._theme_icon_btn.hide()
        self._theme_lbl_btn.show()

        if animate:
            self._anim.stop()
            self._anim.setStartValue(self.width())
            self._anim.setEndValue(_EXPANDED_W)
            self.setMaximumWidth(_EXPANDED_W)
            self._anim.start()
        else:
            self.setFixedWidth(_EXPANDED_W)

    def _collapse(self, animate: bool = True) -> None:
        self._expanded = False
        self._toggle_btn.setText("›")
        self._toggle_btn.setToolTip("Expand sidebar")

        for btn in self._nav_btns.values():
            btn.show()
        for btn in self._lbl_btns.values():
            btn.hide()
        self._theme_icon_btn.show()
        self._theme_lbl_btn.hide()

        if animate:
            self._anim.stop()
            self._anim.setStartValue(self.width())
            self._anim.setEndValue(_COLLAPSED_W)
            self._anim.finished.connect(
                lambda: self.setMaximumWidth(_COLLAPSED_W))
            self._anim.start()
        else:
            self.setFixedWidth(_COLLAPSED_W)
