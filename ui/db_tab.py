from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QPushButton, QLabel,
    QLineEdit, QTableWidget, QTableWidgetItem, QCheckBox,
    QMessageBox, QHeaderView, QFileDialog, QAbstractItemView
)
from PyQt6.QtCore import Qt
import database as db
import csv


class DBTab(QWidget):
    def __init__(self):
        super().__init__()
        self._build_ui()
        self.refresh()

    def _build_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 16, 16, 16)
        layout.setSpacing(10)

        title = QLabel("DB 관리")
        title.setObjectName("label_title")
        layout.addWidget(title)

        # Filter row
        filter_row = QHBoxLayout()
        filter_row.addWidget(QLabel("검색:"))
        self.search_edit = QLineEdit()
        self.search_edit.setPlaceholderText("아이디 또는 닉네임 검색...")
        self.search_edit.textChanged.connect(self.refresh)
        self.search_edit.setMaximumWidth(250)
        filter_row.addWidget(self.search_edit)

        self.not_sent_check = QCheckBox("미발송만 보기")
        self.not_sent_check.stateChanged.connect(self.refresh)
        filter_row.addWidget(self.not_sent_check)

        filter_row.addStretch()

        self.count_label = QLabel("총 0명")
        self.count_label.setStyleSheet("color: #aaaaaa;")
        filter_row.addWidget(self.count_label)

        layout.addLayout(filter_row)

        # Action buttons
        btn_row = QHBoxLayout()
        self.btn_refresh = QPushButton("새로고침")
        self.btn_refresh.clicked.connect(self.refresh)

        self.btn_delete_selected = QPushButton("선택 삭제")
        self.btn_delete_selected.setObjectName("btn_danger")
        self.btn_delete_selected.clicked.connect(self.delete_selected)

        self.btn_export_csv = QPushButton("CSV 내보내기")
        self.btn_export_csv.clicked.connect(self.export_csv)

        self.btn_import_csv = QPushButton("CSV / Excel 가져오기")
        self.btn_import_csv.setObjectName("btn_success")
        self.btn_import_csv.clicked.connect(self.import_csv)

        self.btn_select_all = QPushButton("전체 선택")
        self.btn_select_all.clicked.connect(self.select_all)

        btn_row.addWidget(self.btn_refresh)
        btn_row.addWidget(self.btn_select_all)
        btn_row.addWidget(self.btn_delete_selected)
        btn_row.addStretch()
        btn_row.addWidget(self.btn_export_csv)
        btn_row.addWidget(self.btn_import_csv)
        layout.addLayout(btn_row)

        # Table
        cols = ["", "아이디", "닉네임", "팔로워", "팔로잉", "게시물",
                "카테고리", "비공개", "수집 키워드", "수집일시", "발송 여부"]
        self.table = QTableWidget()
        self.table.setColumnCount(len(cols))
        self.table.setHorizontalHeaderLabels(cols)
        self.table.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        self.table.setAlternatingRowColors(True)
        self.table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.table.verticalHeader().setVisible(False)
        self.table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.table.setColumnWidth(0, 30)
        self.table.setColumnWidth(3, 80)
        self.table.setColumnWidth(4, 80)
        self.table.setColumnWidth(5, 70)
        self.table.setColumnWidth(7, 60)
        self.table.setColumnWidth(10, 80)
        layout.addWidget(self.table)

        self.status_label = QLabel("")
        layout.addWidget(self.status_label)

    def refresh(self):
        search = self.search_edit.text().strip()
        not_sent = self.not_sent_check.isChecked()
        users, total = db.get_users(search=search, not_sent=not_sent, limit=2000)

        self.table.setRowCount(len(users))
        self._user_ids = []

        for i, user in enumerate(users):
            self._user_ids.append(user["id"])
            chk = QTableWidgetItem()
            chk.setCheckState(Qt.CheckState.Unchecked)
            self.table.setItem(i, 0, chk)
            self.table.setItem(i, 1, QTableWidgetItem(user.get("instagram_id", "")))
            self.table.setItem(i, 2, QTableWidgetItem(user.get("nickname", "")))
            self.table.setItem(i, 3, QTableWidgetItem(str(user.get("followers", 0))))
            self.table.setItem(i, 4, QTableWidgetItem(str(user.get("following", 0))))
            self.table.setItem(i, 5, QTableWidgetItem(str(user.get("post_count", 0))))
            self.table.setItem(i, 6, QTableWidgetItem(user.get("category", "")))
            self.table.setItem(i, 7, QTableWidgetItem("🔒" if user.get("is_private") else "공개"))
            self.table.setItem(i, 8, QTableWidgetItem(user.get("source_keyword", "")))
            collected = user.get("collected_at", "")[:16] if user.get("collected_at") else ""
            self.table.setItem(i, 9, QTableWidgetItem(collected))

            sent = db.is_already_sent(user["instagram_id"])
            sent_item = QTableWidgetItem("발송됨" if sent else "-")
            if sent:
                sent_item.setForeground(Qt.GlobalColor.green)
            self.table.setItem(i, 10, sent_item)

        self.count_label.setText(f"총 {total}명 (표시: {len(users)}명)")

    def select_all(self):
        for i in range(self.table.rowCount()):
            self.table.item(i, 0).setCheckState(Qt.CheckState.Checked)

    def _get_checked_ids(self):
        ids = []
        for i in range(self.table.rowCount()):
            if self.table.item(i, 0).checkState() == Qt.CheckState.Checked:
                ids.append(self._user_ids[i])
        return ids

    def delete_selected(self):
        ids = self._get_checked_ids()
        if not ids:
            QMessageBox.warning(self, "선택 없음", "삭제할 항목을 체크해주세요.")
            return
        reply = QMessageBox.question(
            self, "삭제 확인",
            f"선택한 {len(ids)}명을 삭제하시겠습니까?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
        )
        if reply == QMessageBox.StandardButton.Yes:
            db.delete_users(ids)
            self.refresh()

    def export_csv(self):
        path, _ = QFileDialog.getSaveFileName(
            self, "CSV 내보내기", "users.csv", "CSV Files (*.csv)"
        )
        if not path:
            return
        users, _ = db.get_users(limit=100000)
        with open(path, "w", newline="", encoding="utf-8-sig") as f:
            writer = csv.DictWriter(f, fieldnames=[
                "instagram_id", "nickname", "full_name", "followers",
                "following", "post_count", "category", "source_keyword", "collected_at"
            ])
            writer.writeheader()
            for u in users:
                writer.writerow({k: u.get(k, "") for k in writer.fieldnames})
        self.status_label.setText(f"✅ {len(users)}명 내보내기 완료: {path}")

    def import_csv(self):
        path, _ = QFileDialog.getOpenFileName(
            self, "CSV/Excel 가져오기", "", "CSV Files (*.csv);;All Files (*)"
        )
        if not path:
            return
        try:
            if path.endswith(".xlsx") or path.endswith(".xls"):
                self._import_excel(path)
            else:
                self._import_csv(path)
        except Exception as e:
            QMessageBox.critical(self, "가져오기 오류", str(e))

    def _import_csv(self, path):
        with open(path, "r", encoding="utf-8-sig") as f:
            reader = csv.DictReader(f)
            count = 0
            for row in reader:
                instagram_id = row.get("instagram_id") or row.get("아이디") or row.get("id") or ""
                if not instagram_id:
                    continue
                db.insert_user({
                    "instagram_id": instagram_id.strip(),
                    "nickname": row.get("nickname", row.get("닉네임", "")),
                    "full_name": row.get("full_name", ""),
                    "bio": row.get("bio", ""),
                    "followers": int(row.get("followers", row.get("팔로워", 0)) or 0),
                    "following": int(row.get("following", row.get("팔로잉", 0)) or 0),
                    "post_count": int(row.get("post_count", 0) or 0),
                    "category": row.get("category", ""),
                    "is_private": 0,
                    "profile_pic_url": "",
                    "source_keyword": "import",
                    "reel1_views": 0, "reel2_views": 0, "reel3_views": 0,
                    "reel4_views": 0, "reel5_views": 0,
                })
                count += 1
        self.refresh()
        self.status_label.setText(f"✅ {count}명 가져오기 완료")

    def _import_excel(self, path):
        try:
            import openpyxl
        except ImportError:
            raise ImportError("openpyxl 필요: pip install openpyxl")
        wb = openpyxl.load_workbook(path)
        ws = wb.active
        headers = [str(c.value or "").strip().lower() for c in next(ws.iter_rows())]
        count = 0
        for row in ws.iter_rows(min_row=2, values_only=True):
            data = dict(zip(headers, row))
            instagram_id = str(data.get("instagram_id") or data.get("아이디") or data.get("id") or "").strip()
            if not instagram_id:
                continue
            db.insert_user({
                "instagram_id": instagram_id,
                "nickname": str(data.get("nickname", data.get("닉네임", "")) or ""),
                "full_name": str(data.get("full_name", "") or ""),
                "bio": "",
                "followers": int(data.get("followers", data.get("팔로워", 0)) or 0),
                "following": int(data.get("following", data.get("팔로잉", 0)) or 0),
                "post_count": 0,
                "category": "",
                "is_private": 0,
                "profile_pic_url": "",
                "source_keyword": "import",
                "reel1_views": 0, "reel2_views": 0, "reel3_views": 0,
                "reel4_views": 0, "reel5_views": 0,
            })
            count += 1
        self.refresh()
        self.status_label.setText(f"✅ {count}명 가져오기 완료")
