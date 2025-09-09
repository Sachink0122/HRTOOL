# acs_app/utils/style.py
from PyQt5.QtGui import QFont
from PyQt5.QtWidgets import QApplication, QTableWidget, QHeaderView

def apply_app_style(app: QApplication, compact: bool = False):
    """
    Apply a clean, modern QSS theme across the app.
    Call once in app startup, and toggle again for compact mode if needed.
    """
    base_pad = 4 if compact else 8
    base_rad = 8
    qss = f"""
    QWidget {{
        font-size: {12 if compact else 13}px;
    }}
    QMainWindow, QWidget {{
        background: #0b1220;
        color: #e6edf3;
    }}
    QGroupBox {{
        border: 1px solid #24314a;
        border-radius: {base_rad}px;
        margin-top: 12px;
        padding: {base_pad + 4}px;
        background: #0f172a;
    }}
    QGroupBox::title {{
        subcontrol-origin: margin;
        left: 8px;
        padding: 0 4px;
        color: #a5b4cf;
        background: transparent;
    }}
    QLabel {{
        color: #dbe2ee;
    }}
    QLineEdit, QComboBox, QTextEdit, QDateEdit, QDateTimeEdit, QSpinBox {{
        background: #0b1220;
        color: #e6edf3;
        border: 1px solid #2a3a5e;
        border-radius: {base_rad - 2}px;
        padding: {base_pad}px {base_pad + 2}px;
        selection-background-color: #2563eb;
    }}
    QLineEdit:focus, QComboBox:focus, QTextEdit:focus, QDateEdit:focus, QDateTimeEdit:focus, QSpinBox:focus {{
        border: 1px solid #60a5fa;
    }}
    QPushButton {{
        background: #1f2937;
        color: #e6edf3;
        border: 1px solid #2a3a5e;
        padding: {base_pad + 2}px {base_pad + 6}px;
        border-radius: {base_rad}px;
    }}
    QPushButton:hover {{
        background: #24324a;
        border-color: #3b82f6;
    }}
    QPushButton:pressed {{
        background: #1b263a;
    }}
    QToolBar {{
        background: #0f172a;
        spacing: {base_pad + 2}px;
        padding: {base_pad}px;
        border-bottom: 1px solid #24314a;
    }}
    QToolButton {{
        padding: {base_pad}px {base_pad + 4}px;
        border-radius: {base_rad}px;
    }}
    QToolButton:hover {{
        background: #1b263a;
    }}
    QTableWidget {{
        gridline-color: #1e293b;
        alternate-background-color: #0c1628;
        selection-background-color: #0ea5e9;
        selection-color: #0b1220;
        background: #0b1220;
    }}
    QHeaderView::section {{
        background: #111827;
        color: #cbd5e1;
        padding: {base_pad}px;
        border: 0;
        border-right: 1px solid #1e293b;
        font-weight: 600;
    }}
    QScrollBar:vertical {{
        background: #0b1220; width: 12px; margin: 0;
    }}
    QScrollBar::handle:vertical {{
        background: #182338; min-height: 24px; border-radius: 6px;
    }}
    QScrollBar::handle:vertical:hover {{
        background: #1f2c46;
    }}
    """
    app.setStyleSheet(qss)

    # global font (slightly larger for readability)
    f = QFont("Segoe UI", 9 if compact else 10)
    app.setFont(f)


def style_table(table: QTableWidget, stretch_first_col: bool = True):
    """
    Common table niceties: alternating rows, full-row select, header sizing.
    """
    table.setAlternatingRowColors(True)
    table.setSelectionBehavior(QTableWidget.SelectRows)
    table.setEditTriggers(QTableWidget.NoEditTriggers)
    table.verticalHeader().setVisible(False)
    h = table.horizontalHeader()
    if stretch_first_col and table.columnCount() > 0:
        h.setSectionResizeMode(0, QHeaderView.Stretch)
        for i in range(1, table.columnCount()):
            h.setSectionResizeMode(i, QHeaderView.ResizeToContents)
    else:
        for i in range(0, table.columnCount()):
            h.setSectionResizeMode(i, QHeaderView.ResizeToContents)
