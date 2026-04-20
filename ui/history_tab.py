# ─── ui/history_tab.py ────────────────────────────────────────────
from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QPushButton, QLabel,
    QTableWidget, QTableWidgetItem, QHeaderView, QLineEdit, QCheckBox
)
from PyQt6.QtCore import Qt
import database as db


class HistoryTab(QWidget):
    def __init__(self):
        super().__init__()
        self._build_ui()
        self.refresh()

    def _build_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 16, 16, 16)
        layout.setSpacing(10)

        title = QLabel("발송 이력")
        title.setObjectName("label_title")
        layout.addWidget(title)

        filter_row = QHBoxLayout()
        filter_row.addWidget(QLabel("검색:"))
        self.search_edit = QLineEdit()
        self.search_edit.setPlaceholderText("아이디 검색...")
        self.search_edit.textChanged.connect(self.refresh)
        self.search_edit.setMaximumWidth(220)
        filter_row.addWidget(self.search_edit)

        self.only_sent_check = QCheckBox("성공만 보기")
        self.only_sent_check.stateChanged.connect(self.refresh)
        filter_row.addWidget(self.only_sent_check)

        self.only_failed_check = QCheckBox("실패만 보기")
        self.only_failed_check.stateChanged.connect(self.refresh)
        filter_row.addWidget(self.only_failed_check)

        filter_row.addStretch()
        self.count_label = QLabel("")
        filter_row.addWidget(self.count_label)

        layout.addLayout(filter_row)

        btn_row = QHBoxLayout()
        btn_refresh = QPushButton("새로고침")
        btn_refresh.clicked.connect(self.refresh)
        btn_row.addWidget(btn_refresh)
        btn_row.addStretch()
        layout.addLayout(btn_row)

        # Stats bar
        self.stats_label = QLabel("")
        self.stats_label.setStyleSheet("color: #aaaaaa; font-size: 12px;")
        layout.addWidget(self.stats_label)

        cols = ["아이디", "발송 계정", "템플릿", "상태", "발송일시", "오류 메시지"]
        self.table = QTableWidget()
        self.table.setColumnCount(len(cols))
        self.table.setHorizontalHeaderLabels(cols)
        self.table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        self.table.setAlternatingRowColors(True)
        self.table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.table.verticalHeader().setVisible(False)
        self.table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.table.setColumnWidth(1, 130)
        self.table.setColumnWidth(2, 110)
        self.table.setColumnWidth(3, 70)
        self.table.setColumnWidth(4, 140)
        self.table.setColumnWidth(5, 180)
        layout.addWidget(self.table)

    def refresh(self):
        search = self.search_edit.text().strip().lower()
        only_sent = self.only_sent_check.isChecked()
        only_failed = self.only_failed_check.isChecked()

        all_history = db.get_history(limit=2000)

        filtered = []
        for h in all_history:
            if search and search not in (h.get("instagram_id") or "").lower():
                continue
            if only_sent and h.get("status") != "sent":
                continue
            if only_failed and h.get("status") != "failed":
                continue
            filtered.append(h)

        total_sent = sum(1 for h in all_history if h.get("status") == "sent")
        total_failed = sum(1 for h in all_history if h.get("status") == "failed")
        self.stats_label.setText(
            f"전체 발송: {len(all_history)}건  |  성공: {total_sent}건  |  실패: {total_failed}건"
        )
        self.count_label.setText(f"표시: {len(filtered)}건")

        self.table.setRowCount(len(filtered))
        for i, h in enumerate(filtered):
            self.table.setItem(i, 0, QTableWidgetItem(h.get("instagram_id", "")))
            self.table.setItem(i, 1, QTableWidgetItem(h.get("account_name", "-")))
            self.table.setItem(i, 2, QTableWidgetItem(h.get("template_name", "-")))
            status = h.get("status", "")
            status_item = QTableWidgetItem(status)
            if status == "sent":
                status_item.setForeground(Qt.GlobalColor.green)
            elif status == "failed":
                status_item.setForeground(Qt.GlobalColor.red)
            self.table.setItem(i, 3, status_item)
            sent_at = (h.get("sent_at") or "")[:16]
            self.table.setItem(i, 4, QTableWidgetItem(sent_at))
            self.table.setItem(i, 5, QTableWidgetItem(h.get("error_msg", "")))
