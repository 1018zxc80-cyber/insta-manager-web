import sys
import os

# Add project root to path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from PyQt6.QtWidgets import QApplication
from PyQt6.QtCore import Qt
from ui.main_window import MainWindow
from style import DARK_STYLE


def main():
    app = QApplication(sys.argv)
    app.setApplicationName("인스타그램 DB & DM 관리")
    app.setStyleSheet(DARK_STYLE)

    # Qt6 versions differ on High DPI support, so only enable it when present.
    if hasattr(Qt.ApplicationAttribute, "AA_UseHighDpiPixmaps"):
        app.setAttribute(Qt.ApplicationAttribute.AA_UseHighDpiPixmaps)

    window = MainWindow()
    window.show()

    sys.exit(app.exec())


if __name__ == "__main__":
    main()
