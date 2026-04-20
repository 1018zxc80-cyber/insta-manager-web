DARK_STYLE = """
QMainWindow, QWidget {
    background-color: #f6f8fc;
    color: #1f2937;
    font-family: 'Malgun Gothic', 'Apple SD Gothic Neo', sans-serif;
    font-size: 13px;
}

QMainWindow {
    background-color: #eef3f9;
}

QTabWidget::pane {
    border: 1px solid #d7dfeb;
    background-color: #f6f8fc;
    top: -1px;
}

QTabBar::tab {
    background-color: #e9eef6;
    color: #5b6472;
    padding: 10px 22px;
    margin-right: 4px;
    border: 1px solid #d7dfeb;
    border-bottom: none;
    border-top-left-radius: 8px;
    border-top-right-radius: 8px;
    font-weight: 600;
}

QTabBar::tab:selected {
    background-color: #ffffff;
    color: #1e3a5f;
    border-top: 3px solid #4f8cff;
}

QTabBar::tab:hover:!selected {
    background-color: #f4f7fb;
    color: #24364d;
}

QPushButton {
    background-color: #ffffff;
    color: #24364d;
    border: 1px solid #ccd7e6;
    padding: 9px 18px;
    border-radius: 8px;
    font-weight: 600;
}

QPushButton:hover {
    background-color: #f5f8fc;
    border: 1px solid #aebdd2;
}

QPushButton:pressed {
    background-color: #e8eef7;
}

QPushButton#btn_primary {
    background-color: #4f8cff;
    color: #ffffff;
    border: 1px solid #3d74db;
}

QPushButton#btn_primary:hover {
    background-color: #3f7ef8;
    border: 1px solid #3369d5;
}

QPushButton#btn_success {
    background-color: #22a06b;
    color: #ffffff;
    border: 1px solid #1a8558;
}

QPushButton#btn_success:hover {
    background-color: #1b8c5d;
}

QPushButton#btn_danger {
    background-color: #ef6b6b;
    color: #ffffff;
    border: 1px solid #dc5555;
}

QPushButton#btn_danger:hover {
    background-color: #e85b5b;
}

QPushButton:disabled {
    background-color: #edf1f6;
    color: #9aa5b4;
    border: 1px solid #d7dfeb;
}

QLineEdit, QTextEdit, QSpinBox, QDoubleSpinBox, QComboBox {
    background-color: #ffffff;
    color: #1f2937;
    border: 1px solid #cfd9e6;
    padding: 7px 10px;
    border-radius: 8px;
    selection-background-color: #cfe0ff;
    selection-color: #163254;
}

QLineEdit:focus, QTextEdit:focus, QSpinBox:focus, QDoubleSpinBox:focus, QComboBox:focus {
    border: 1px solid #4f8cff;
}

QComboBox::drop-down {
    border: none;
    width: 28px;
}

QComboBox QAbstractItemView {
    background-color: #ffffff;
    color: #1f2937;
    selection-background-color: #dce8ff;
    selection-color: #163254;
    border: 1px solid #cfd9e6;
}

QTableWidget {
    background-color: #ffffff;
    color: #1f2937;
    gridline-color: #e3e9f2;
    border: 1px solid #d7dfeb;
    border-radius: 10px;
    selection-background-color: #dce8ff;
    selection-color: #163254;
    alternate-background-color: #f8fbff;
}

QTableWidget::item {
    padding: 6px;
}

QTableWidget::item:selected {
    background-color: #dce8ff;
    color: #163254;
}

QHeaderView::section {
    background-color: #eef3f9;
    color: #4a5870;
    padding: 8px;
    border: none;
    border-right: 1px solid #d7dfeb;
    border-bottom: 1px solid #d7dfeb;
    font-weight: 700;
}

QScrollBar:vertical {
    background-color: #eef3f9;
    width: 10px;
    border: none;
}

QScrollBar::handle:vertical {
    background-color: #cad5e3;
    min-height: 24px;
    border-radius: 5px;
}

QScrollBar::handle:vertical:hover {
    background-color: #aebdd2;
}

QScrollBar:horizontal {
    background-color: #eef3f9;
    height: 10px;
    border: none;
}

QScrollBar::handle:horizontal {
    background-color: #cad5e3;
    min-width: 24px;
    border-radius: 5px;
}

QScrollBar::handle:horizontal:hover {
    background-color: #aebdd2;
}

QGroupBox {
    background-color: #ffffff;
    border: 1px solid #dbe4ef;
    border-radius: 12px;
    margin-top: 16px;
    padding: 16px 14px 14px 14px;
    color: #31445c;
    font-weight: 700;
}

QGroupBox::title {
    subcontrol-origin: margin;
    left: 14px;
    padding: 0 6px;
    color: #3d74db;
    background-color: #ffffff;
}

QLabel {
    color: #49566b;
}

QLabel#label_title {
    color: #18283b;
    font-size: 22px;
    font-weight: 800;
    padding-bottom: 4px;
}

QLabel#label_status {
    color: #22a06b;
}

QLabel#label_error {
    color: #e85b5b;
}

QProgressBar {
    background-color: #e8eef7;
    border: 1px solid #d7dfeb;
    border-radius: 8px;
    text-align: center;
    color: #31507a;
    height: 20px;
    font-weight: 700;
}

QProgressBar::chunk {
    background-color: #4f8cff;
    border-radius: 7px;
}

QCheckBox, QRadioButton {
    color: #425065;
    spacing: 8px;
}

QCheckBox::indicator, QRadioButton::indicator {
    width: 16px;
    height: 16px;
}

QCheckBox::indicator {
    background-color: #ffffff;
    border: 1px solid #b8c6d8;
    border-radius: 4px;
}

QCheckBox::indicator:checked {
    background-color: #4f8cff;
    border: 1px solid #4f8cff;
}

QRadioButton::indicator {
    background-color: #ffffff;
    border: 1px solid #b8c6d8;
    border-radius: 8px;
}

QRadioButton::indicator:checked {
    background-color: #4f8cff;
    border: 1px solid #4f8cff;
}

QSplitter::handle {
    background-color: #d7dfeb;
}

QStatusBar {
    background-color: #ffffff;
    color: #5c6b80;
    border-top: 1px solid #d7dfeb;
}

QMessageBox, QDialog {
    background-color: #f6f8fc;
    color: #1f2937;
}
"""
