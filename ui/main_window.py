from PyQt6.QtWidgets import (
    QMainWindow, QTabWidget, QWidget, QStatusBar, QLabel
)
from PyQt6.QtCore import Qt
from PyQt6.QtGui import QIcon

from ui.account_tab import AccountTab
from ui.extract_tab import ExtractTab
from ui.db_tab import DBTab
from ui.dm_tab import DMTab
from ui.history_tab import HistoryTab
from ui.settings_tab import SettingsTab
import database as db


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        db.init_db()

        self.setWindowTitle("인스타그램 DB 추출 & DM 관리 v1.0")
        self.setMinimumSize(1100, 700)
        self.resize(1280, 800)

        self._build_ui()
        self._build_status_bar()

    def _build_ui(self):
        self.tabs = QTabWidget()
        self.tabs.setTabPosition(QTabWidget.TabPosition.North)
        self.tabs.setMovable(False)

        self.account_tab = AccountTab()
        self.extract_tab = ExtractTab()
        self.db_tab = DBTab()
        self.dm_tab = DMTab()
        self.history_tab = HistoryTab()
        self.settings_tab = SettingsTab()

        self.tabs.addTab(self.account_tab,  "👤  계정 관리")
        self.tabs.addTab(self.extract_tab,  "🔍  DB 추출")
        self.tabs.addTab(self.db_tab,       "🗂  DB 관리")
        self.tabs.addTab(self.dm_tab,       "✉️  DM 발송")
        self.tabs.addTab(self.history_tab,  "📋  발송 이력")
        self.tabs.addTab(self.settings_tab, "⚙️  설정")

        self.tabs.currentChanged.connect(self._on_tab_changed)
        self.setCentralWidget(self.tabs)

    def _build_status_bar(self):
        self.status_bar = QStatusBar()
        self.setStatusBar(self.status_bar)
        user_count = db.get_user_count()
        self._status_db_label = QLabel(f"DB: {user_count}명")
        self._status_db_label.setStyleSheet("color: #aaaaaa; margin-right: 10px;")
        self.status_bar.addPermanentWidget(self._status_db_label)
        self.status_bar.showMessage("준비 완료")

    def _on_tab_changed(self, index):
        tab = self.tabs.widget(index)
        if hasattr(tab, 'refresh'):
            tab.refresh()
        user_count = db.get_user_count()
        self._status_db_label.setText(f"DB: {user_count}명")
