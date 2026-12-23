"""Shared desktop colours and control geometry."""

from PySide6.QtCore import Qt
from PySide6.QtGui import QFontDatabase

BLUE = "#4B6CAF"


def fixed(widget):
    font = QFontDatabase.systemFont(QFontDatabase.FixedFont)
    font.setPixelSize(12)
    widget.setFont(font)
    return widget


def install(app):
    app.setStyle("Fusion")
    hints = app.styleHints()

    def apply(scheme):
        dark = scheme == Qt.ColorScheme.Dark or (
            scheme == Qt.ColorScheme.Unknown
            and app.palette().window().color().lightness() < 128
        )
        app.setStyleSheet(stylesheet(dark))

    apply(hints.colorScheme())
    hints.colorSchemeChanged.connect(apply)


def stylesheet(dark):
    bg, side, panel, control, hover, fg, muted, edge, selected, thumb = (
        (
            "#191C21",
            "#15181D",
            "#22262D",
            "#2C313A",
            "#373E49",
            "#EDF0F5",
            "#A6B0C0",
            "#404856",
            "#293C60",
            "#525B69",
        )
        if dark
        else (
            "#FFFFFF",
            "#F2F4F8",
            "#F6F8FB",
            "#EBEFF5",
            "#DFE5EF",
            "#202938",
            "#5C697E",
            "#D7DEE9",
            "#DCE6F8",
            "#BFC8D6",
        )
    )
    return f"""
    QWidget {{color:{fg};font-size:13px;selection-background-color:{BLUE};selection-color:white;}}
    Window, QDialog, QMessageBox, QMenu, QPlainTextEdit, QComboBox QAbstractItemView {{background:{bg};}}
    QWidget#sidebar {{background:{side};}}
    QGraphicsView#chart {{background:{panel};border:none;}}
    QWidget#card {{background:{panel};border-radius:6px;}}
    QLabel#heading {{font-size:18px;font-weight:600;}}
    QLabel#brand {{font-size:15px;font-weight:600;}}
    QLabel#muted, QLabel#status {{color:{muted};font-size:12px;}}
    QLabel#metric {{font-weight:600;}}
    QPushButton,QComboBox,QSpinBox,QLineEdit {{border:1px solid transparent;border-radius:6px;background:{control};padding:5px 10px;min-height:17px;}}
    QLineEdit,QSpinBox {{background:{bg};border-color:{edge};padding:5px 8px;}}
    QPushButton::menu-indicator {{subcontrol-position:right center;right:6px;}}
    QPushButton::menu-indicator:open {{top:1px;}}
    QPushButton:has-menu {{padding-right:22px;}}
    QPushButton:hover,QComboBox:hover,QMenu::item:selected {{background:{hover};}}
    QPushButton:focus,QLineEdit:focus,QSpinBox:focus,QComboBox:focus {{border-color:{BLUE};}}
    QPushButton:pressed,QPushButton#primary,QPushButton#primary:hover:pressed {{background:{BLUE};color:white;}}
    QPushButton#primary:hover {{background:#405E9C;}}
    QPushButton:disabled,QComboBox:disabled {{color:{muted};}}
    QComboBox {{padding-right:21px;}}
    QMenu {{border:1px solid {edge};padding:4px;}}
    QMenu::item {{padding:5px 18px;border-radius:5px;}}
    QTabWidget::pane,QTabBar,QListWidget,QTableWidget,QHeaderView,QPlainTextEdit {{border:0;background:transparent;outline:0;}}
    QTabWidget::tab-bar {{alignment:left;}}
    QTabBar::tab {{background:transparent;color:{muted};padding:7px 12px;border:0;border-radius:6px;margin-right:2px;}}
    QTabBar::tab:hover,QListWidget::item:hover {{background:{control};}}
    QTabBar::tab:selected {{color:white;background:{BLUE};}}
    QListWidget::item {{padding:8px 4px;margin:2px 0;border-radius:6px;}}
    QListWidget::item:selected,QTableWidget::item:selected {{background:{selected};color:{fg};}}
    QTableWidget {{alternate-background-color:{panel};}}
    QTableWidget::item {{padding:0 6px;border:0;}}
    QHeaderView::section {{background:{bg};color:{muted};font-size:12px;font-weight:600;padding:6px;border:0;}}
    QScrollBar {{background:transparent;border:0;margin:0;}}
    QScrollBar:vertical {{width:8px;}}
    QScrollBar:horizontal {{height:8px;}}
    QScrollBar::handle {{background:{thumb};border-radius:3px;min-height:24px;min-width:24px;}}
    QScrollBar::handle:hover {{background:{muted};}}
    QScrollBar::add-line,QScrollBar::sub-line {{width:0;height:0;}}
    QScrollBar::add-page,QScrollBar::sub-page {{background:transparent;}}
    QToolTip {{color:{fg};background:{panel};border:1px solid {edge};padding:4px;}}
    """
