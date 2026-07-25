DARK_STYLESHEET = """
QWidget { background: #101114; color: #f4f4f5; font-family: "Segoe UI"; font-size: 14px; }
QMainWindow, QDialog { background: #101114; }
QFrame#sidebar { background: #17181c; border-right: 1px solid #27282d; }
QPushButton { background: #23252a; border: 0; border-radius: 8px; padding: 9px 14px; }
QPushButton:hover { background: #303238; }
QPushButton:checked, QPushButton#accent { background: #e53935; color: white; }
QLineEdit, QComboBox, QListWidget, QTableWidget {
  background: #191a1f; border: 1px solid #303238; border-radius: 8px; padding: 8px;
}
QSlider::groove:horizontal { height: 5px; background: #34363c; border-radius: 2px; }
QSlider::handle:horizontal { width: 14px; margin: -5px 0; background: #e53935; border-radius: 7px; }
QSlider::sub-page:horizontal { background: #e53935; }
QHeaderView::section { background: #191a1f; border: 0; padding: 8px; }
QScrollBar:vertical { width: 10px; background: transparent; }
QScrollBar::handle:vertical { background: #3b3d44; border-radius: 5px; min-height: 24px; }
QLabel#title { font-size: 26px; font-weight: 700; }
QLabel#muted { color: #a1a1aa; }
"""

