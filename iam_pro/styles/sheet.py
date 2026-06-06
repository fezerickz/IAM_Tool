"""Build a complete QSS stylesheet from token dict."""
from __future__ import annotations
from styles._tokens import TOKENS


def build(theme: str) -> str:
    t = TOKENS[theme]
    return f"""
/* ── Global ──────────────────────────────────────────────────── */
QWidget {{
    background-color: {t['bg']};
    color: {t['text']};
    font-family: -apple-system, "SF Pro Text", "Segoe UI", sans-serif;
    font-size: 13px;
    border: none;
    outline: none;
}}
QWidget:focus {{ outline: none; }}

/* ── Main window ──────────────────────────────────────────────── */
QMainWindow, QDialog {{
    background-color: {t['bg']};
}}

/* ── Sidebar panel ────────────────────────────────────────────── */
#Sidebar {{
    background-color: {t['surface']};
    border-right: 1px solid {t['border']};
}}
#SidebarBtn {{
    background: transparent;
    color: {t['text_muted']};
    border: none;
    border-radius: {t['radius']};
    padding: 10px 8px;
    text-align: left;
    font-size: 18px;
}}
#SidebarBtn:hover {{
    background: {t['border_light']};
    color: {t['text']};
}}
#SidebarBtn[active="true"] {{
    background: {t['accent']}22;
    color: {t['accent']};
}}
#SidebarLabelBtn {{
    background: transparent;
    color: {t['text_muted']};
    border: none;
    border-radius: {t['radius']};
    padding: 10px 12px;
    text-align: left;
    font-size: 13px;
}}
#SidebarLabelBtn:hover {{
    background: {t['border_light']};
    color: {t['text']};
}}
#SidebarLabelBtn[active="true"] {{
    background: {t['accent']}22;
    color: {t['accent']};
    font-weight: 600;
}}
#ToggleBtn {{
    background: transparent;
    color: {t['text_dim']};
    border: none;
    border-radius: {t['radius_sm']};
    font-size: 16px;
    padding: 4px;
}}
#ToggleBtn:hover {{
    color: {t['text']};
    background: {t['border_light']};
}}

/* ── Content area ─────────────────────────────────────────────── */
#ContentArea {{
    background-color: {t['bg']};
}}
#ViewHeader {{
    background: transparent;
    border-bottom: 1px solid {t['border']};
    padding: 0 0 8px 0;
}}
#ViewTitle {{
    font-size: 20px;
    font-weight: 700;
    color: {t['text']};
    background: transparent;
}}

/* ── Cards / section frames ───────────────────────────────────── */
#Card {{
    background: {t['card']};
    border: 1px solid {t['border']};
    border-radius: {t['radius']};
}}
#SectionSep {{
    background: {t['border']};
    max-height: 1px;
    min-height: 1px;
    border: none;
}}

/* ── Form labels ──────────────────────────────────────────────── */
#FieldLabel {{
    color: {t['text_muted']};
    font-size: 12px;
    font-weight: 500;
    background: transparent;
}}

/* ── Input fields ─────────────────────────────────────────────── */
QLineEdit, QTextEdit, QPlainTextEdit {{
    background: {t['input_bg']};
    color: {t['text']};
    border: 1px solid {t['input_border']};
    border-radius: {t['radius_sm']};
    padding: 6px 8px;
    selection-background-color: {t['accent']}44;
}}
QLineEdit:focus, QTextEdit:focus, QPlainTextEdit:focus {{
    border: 1px solid {t['accent']};
}}
QLineEdit:disabled, QTextEdit:disabled, QPlainTextEdit:disabled {{
    color: {t['text_dim']};
    background: {t['surface']};
}}

/* ── ComboBox ─────────────────────────────────────────────────── */
QComboBox {{
    background: {t['input_bg']};
    color: {t['text']};
    border: 1px solid {t['input_border']};
    border-radius: {t['radius_sm']};
    padding: 6px 8px;
    min-width: 120px;
}}
QComboBox:focus {{
    border: 1px solid {t['accent']};
}}
QComboBox::drop-down {{
    border: none;
    width: 20px;
}}
QComboBox::down-arrow {{
    image: none;
    width: 0;
    height: 0;
    border-left: 4px solid transparent;
    border-right: 4px solid transparent;
    border-top: 5px solid {t['text_muted']};
}}
QComboBox QAbstractItemView {{
    background: {t['card']};
    color: {t['text']};
    border: 1px solid {t['border']};
    border-radius: {t['radius_sm']};
    selection-background-color: {t['accent']}33;
    outline: none;
    padding: 2px;
}}

/* ── Radio buttons ────────────────────────────────────────────── */
QRadioButton {{
    color: {t['text']};
    background: transparent;
    spacing: 6px;
}}
QRadioButton::indicator {{
    width: 14px;
    height: 14px;
    border-radius: 7px;
    border: 2px solid {t['input_border']};
    background: {t['input_bg']};
}}
QRadioButton::indicator:checked {{
    border: 2px solid {t['accent']};
    background: {t['accent']};
}}
QRadioButton::indicator:hover {{
    border-color: {t['accent']};
}}

/* ── Primary button ───────────────────────────────────────────── */
QPushButton {{
    background: {t['accent']};
    color: {t['accent_text']};
    border: none;
    border-radius: {t['radius']};
    padding: 7px 16px;
    font-weight: 600;
    font-size: 13px;
}}
QPushButton:hover {{
    background: {t['accent_hover']};
}}
QPushButton:pressed {{
    background: {t['accent_press']};
}}
QPushButton:disabled {{
    background: {t['border']};
    color: {t['text_dim']};
}}

/* ── Secondary / ghost button ─────────────────────────────────── */
QPushButton#SecBtn {{
    background: transparent;
    color: {t['text_muted']};
    border: 1px solid {t['border']};
    border-radius: {t['radius']};
    padding: 6px 14px;
    font-weight: 500;
}}
QPushButton#SecBtn:hover {{
    border-color: {t['text_muted']};
    color: {t['text']};
    background: {t['border_light']}44;
}}

/* ── Icon-only copy button ────────────────────────────────────── */
QPushButton#CopyBtn {{
    background: transparent;
    color: {t['text_dim']};
    border: 1px solid {t['border']};
    border-radius: {t['radius_sm']};
    padding: 4px 6px;
    font-size: 14px;
    font-weight: 600;
    min-width: 28px;
    max-width: 28px;
    min-height: 28px;
    max-height: 28px;
}}
QPushButton#CopyBtn:hover {{
    border-color: {t['accent']};
    color: {t['accent']};
}}

/* ── Danger button ────────────────────────────────────────────── */
QPushButton#DangerBtn {{
    background: {t['error_bg']};
    color: {t['error']};
    border: 1px solid {t['error']};
}}
QPushButton#DangerBtn:hover {{
    background: {t['error']};
    color: #FFFFFF;
}}

/* ── Success button ───────────────────────────────────────────── */
QPushButton#SuccessBtn {{
    background: {t['success_bg']};
    color: {t['success']};
    border: 1px solid {t['success']};
}}
QPushButton#SuccessBtn:hover {{
    background: {t['success']};
    color: #FFFFFF;
}}

/* ── Scrollbars ───────────────────────────────────────────────── */
QScrollBar:vertical {{
    background: transparent;
    width: 6px;
    margin: 0;
}}
QScrollBar::handle:vertical {{
    background: {t['border_light']};
    border-radius: 3px;
    min-height: 20px;
}}
QScrollBar::handle:vertical:hover {{
    background: {t['text_dim']};
}}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{ height: 0; }}
QScrollBar:horizontal {{
    background: transparent;
    height: 6px;
    margin: 0;
}}
QScrollBar::handle:horizontal {{
    background: {t['border_light']};
    border-radius: 3px;
    min-width: 20px;
}}
QScrollBar::handle:horizontal:hover {{
    background: {t['text_dim']};
}}
QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal {{ width: 0; }}

/* ── QScrollArea ──────────────────────────────────────────────── */
QScrollArea {{ background: transparent; border: none; }}
QScrollArea > QWidget > QWidget {{ background: transparent; }}

/* ── Table view ───────────────────────────────────────────────── */
QTableView {{
    background: {t['card']};
    alternate-background-color: {t['row_odd']};
    color: {t['text']};
    border: 1px solid {t['border']};
    border-radius: {t['radius']};
    gridline-color: {t['border']};
    selection-background-color: {t['row_sel']};
    selection-color: {t['text']};
}}
QTableView::item {{
    padding: 6px 8px;
    border: none;
}}
QTableView::item:selected {{
    background: {t['row_sel']};
    color: {t['text']};
}}
QHeaderView::section {{
    background: {t['surface']};
    color: {t['text_muted']};
    border: none;
    border-bottom: 1px solid {t['border']};
    border-right: 1px solid {t['border']};
    padding: 6px 8px;
    font-weight: 600;
    font-size: 12px;
}}
QHeaderView::section:last {{ border-right: none; }}

/* ── Status bar ───────────────────────────────────────────────── */
QStatusBar {{
    background: {t['surface']};
    color: {t['text_muted']};
    border-top: 1px solid {t['border']};
    font-size: 12px;
    padding: 2px 8px;
}}

/* ── Splitter ─────────────────────────────────────────────────── */
QSplitter::handle {{
    background: {t['border']};
}}
QSplitter::handle:horizontal {{ width: 1px; }}
QSplitter::handle:vertical   {{ height: 1px; }}

/* ── Tool tips ────────────────────────────────────────────────── */
QToolTip {{
    background: {t['card']};
    color: {t['text']};
    border: 1px solid {t['border']};
    border-radius: {t['radius_sm']};
    padding: 4px 8px;
    font-size: 12px;
}}

/* ── KPI strip ────────────────────────────────────────────────── */
#KpiStrip {{
    background: {t['surface']};
    border: 1px solid {t['border']};
    border-radius: {t['radius']};
}}
#KpiValue {{
    font-size: 22px;
    font-weight: 700;
    color: {t['accent']};
    background: transparent;
}}
#KpiLabel {{
    font-size: 11px;
    color: {t['text_muted']};
    background: transparent;
}}
#KpiOverdue {{
    font-size: 22px;
    font-weight: 700;
    color: {t['error']};
    background: transparent;
}}

/* ── Autosave indicator ───────────────────────────────────────── */
#SaveIndicator {{
    color: {t['text_dim']};
    font-size: 11px;
    background: transparent;
}}
#SaveIndicator[state="saving"] {{
    color: {t['warning']};
}}
#SaveIndicator[state="saved"] {{
    color: {t['success']};
}}

/* ── Toast notification ───────────────────────────────────────── */
#Toast {{
    background: {t['card']};
    border: 1px solid {t['border']};
    border-radius: {t['radius']};
    padding: 10px 16px;
}}
#ToastMsg {{
    color: {t['text']};
    font-size: 13px;
    background: transparent;
}}

/* ── Search bar ───────────────────────────────────────────────── */
#SearchEntry {{
    background: {t['input_bg']};
    border: 1px solid {t['input_border']};
    border-radius: 16px;
    padding: 6px 14px 6px 32px;
    font-size: 13px;
}}
#SearchEntry:focus {{
    border-color: {t['accent']};
}}

/* ── Filter bar ───────────────────────────────────────────────── */
#FilterBar {{
    background: {t['surface']};
    border: 1px solid {t['border']};
    border-radius: {t['radius']};
    padding: 4px 8px;
}}

/* ── Clock bar ────────────────────────────────────────────────── */
#ClockBar {{
    background: {t['surface']};
    border-bottom: 1px solid {t['border']};
}}
#ClockLabel {{
    color: {t['text_muted']};
    font-size: 12px;
    background: transparent;
    letter-spacing: 0.3px;
}}

/* ── Aging badge ──────────────────────────────────────────────── */
#AgingBadge {{
    border-radius: 10px;
    padding: 2px 10px;
    font-size: 11px;
    font-weight: 600;
    background: transparent;
    color: {t['text_dim']};
}}
#AgingBadge[sla="ok"] {{
    background: {t['sla_ok_bg']};
    color: {t['sla_ok_fg']};
}}
#AgingBadge[sla="warn"] {{
    background: {t['sla_warn_bg']};
    color: {t['sla_warn_fg']};
}}
#AgingBadge[sla="over"] {{
    background: {t['sla_over_bg']};
    color: {t['sla_over_fg']};
}}
#AgingBadge[sla="closed"] {{
    background: {t['border']};
    color: {t['text_dim']};
}}

/* ── Duplicate warning banner ─────────────────────────────────── */
#DupWarning {{
    background: {t['warning_bg']};
    border: 1px solid {t['warning']};
    border-radius: {t['radius_sm']};
    padding: 4px 10px;
}}
#DupWarningText {{
    color: {t['warning']};
    font-size: 12px;
    font-weight: 600;
    background: transparent;
}}
QPushButton#DupViewBtn {{
    background: transparent;
    color: {t['warning']};
    border: 1px solid {t['warning']};
    border-radius: {t['radius_sm']};
    padding: 2px 8px;
    font-size: 11px;
    font-weight: 600;
}}
QPushButton#DupViewBtn:hover {{
    background: {t['warning']};
    color: #000000;
}}

/* ── Bulk-action bar (reports) ────────────────────────────────── */
#BulkBar {{
    background: {t['accent']}22;
    border: 1px solid {t['accent']}66;
    border-radius: {t['radius']};
    padding: 4px 8px;
}}
#BulkCount {{
    color: {t['accent']};
    font-size: 12px;
    font-weight: 600;
    background: transparent;
}}
QPushButton#BulkStatusBtn {{
    background: {t['surface']};
    color: {t['text']};
    border: 1px solid {t['border']};
    border-radius: {t['radius_sm']};
    padding: 4px 12px;
    font-size: 12px;
}}
QPushButton#BulkStatusBtn:hover {{
    border-color: {t['accent']};
    color: {t['accent']};
}}

/* ── Snippet dialog ───────────────────────────────────────────── */
#SnippetItem {{
    background: transparent;
    color: {t['text']};
    border: none;
    border-radius: {t['radius_sm']};
    padding: 6px 10px;
    text-align: left;
    font-size: 13px;
}}
#SnippetItem:hover {{
    background: {t['border_light']};
}}
#SnippetItem:pressed {{
    background: {t['accent']}33;
}}
"""
