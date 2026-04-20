from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QPushButton, QTableWidget,
    QTableWidgetItem, QLabel, QLineEdit, QSpinBox, QComboBox,
    QGroupBox, QDialog, QFormLayout, QMessageBox, QHeaderView
)
from PyQt6.QtCore import Qt, pyqtSignal, QThread
import database as db
import instagram_client as ig


class LoginThread(QThread):
    result = pyqtSignal(dict, int)  # result_dict, account_id

    def __init__(self, account_id, username, password, proxy=None, session=None):
        super().__init__()
        self.account_id = account_id
        self.username = username
        self.password = password
        self.proxy = proxy
        self.session = session

    def run(self):
        client = ig.get_client(self.account_id)
        result = client.login(
            self.username, self.password,
            proxy=self.proxy, session_data=self.session
        )
        self.result.emit(result, self.account_id)


class AddAccountDialog(QDialog):
    def __init__(self, parent=None, proxies=None):
        super().__init__(parent)
        self.setWindowTitle("계정 추가")
        self.setMinimumWidth(400)
        self.proxies = proxies or []
        self._build_ui()

    def _build_ui(self):
        layout = QFormLayout(self)
        layout.setSpacing(12)

        self.username_edit = QLineEdit()
        self.username_edit.setPlaceholderText("인스타그램 아이디")
        layout.addRow("아이디:", self.username_edit)

        self.password_edit = QLineEdit()
        self.password_edit.setEchoMode(QLineEdit.EchoMode.Password)
        self.password_edit.setPlaceholderText("비밀번호")
        layout.addRow("비밀번호:", self.password_edit)

        self.daily_limit = QSpinBox()
        self.daily_limit.setRange(1, 100)
        self.daily_limit.setValue(10)
        layout.addRow("일일 DM 한도:", self.daily_limit)

        self.proxy_combo = QComboBox()
        self.proxy_combo.addItem("프록시 없음", None)
        for p in self.proxies:
            self.proxy_combo.addItem(f"{p['host']}:{p['port']}", p["id"])
        layout.addRow("프록시:", self.proxy_combo)

        btn_row = QHBoxLayout()
        self.btn_ok = QPushButton("추가")
        self.btn_ok.setObjectName("btn_primary")
        self.btn_ok.clicked.connect(self.accept)
        btn_cancel = QPushButton("취소")
        btn_cancel.clicked.connect(self.reject)
        btn_row.addWidget(self.btn_ok)
        btn_row.addWidget(btn_cancel)
        layout.addRow(btn_row)

    def get_data(self):
        return {
            "username": self.username_edit.text().strip(),
            "password": self.password_edit.text(),
            "daily_limit": self.daily_limit.value(),
            "proxy_id": self.proxy_combo.currentData()
        }


class AccountTab(QWidget):
    def __init__(self):
        super().__init__()
        self._build_ui()
        self.refresh()

    def _build_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 16, 16, 16)
        layout.setSpacing(12)

        title = QLabel("계정 관리")
        title.setObjectName("label_title")
        layout.addWidget(title)

        desc = QLabel("인스타그램 계정을 등록하고 로그인 상태를 관리합니다.")
        desc.setStyleSheet("color: #888888; font-size: 12px;")
        layout.addWidget(desc)

        # Button row
        btn_row = QHBoxLayout()
        self.btn_add = QPushButton("+ 계정 추가")
        self.btn_add.setObjectName("btn_primary")
        self.btn_add.clicked.connect(self.add_account)

        self.btn_login = QPushButton("▶ 로그인")
        self.btn_login.setObjectName("btn_success")
        self.btn_login.clicked.connect(self.login_selected)

        self.btn_logout = QPushButton("⏹ 로그아웃")
        self.btn_logout.clicked.connect(self.logout_selected)

        self.btn_delete = QPushButton("삭제")
        self.btn_delete.setObjectName("btn_danger")
        self.btn_delete.clicked.connect(self.delete_selected)

        self.btn_refresh = QPushButton("새로고침")
        self.btn_refresh.clicked.connect(self.refresh)

        btn_row.addWidget(self.btn_add)
        btn_row.addWidget(self.btn_login)
        btn_row.addWidget(self.btn_logout)
        btn_row.addWidget(self.btn_delete)
        btn_row.addStretch()
        btn_row.addWidget(self.btn_refresh)
        layout.addLayout(btn_row)

        # Table
        self.table = QTableWidget()
        self.table.setColumnCount(6)
        self.table.setHorizontalHeaderLabels(["ID", "아이디", "일일 한도", "프록시", "상태", "마지막 세션"])
        self.table.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        self.table.setAlternatingRowColors(True)
        self.table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.table.verticalHeader().setVisible(False)
        self.table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        layout.addWidget(self.table)

        self.status_label = QLabel("")
        layout.addWidget(self.status_label)

    def refresh(self):
        accounts = db.get_all_accounts()
        proxies = {p["id"]: p for p in db.get_all_proxies()}
        self.table.setRowCount(len(accounts))
        for i, acc in enumerate(accounts):
            self.table.setItem(i, 0, QTableWidgetItem(str(acc["id"])))
            self.table.setItem(i, 1, QTableWidgetItem(acc["username"]))
            self.table.setItem(i, 2, QTableWidgetItem(str(acc["daily_limit"])))
            proxy_text = "없음"
            if acc.get("proxy_id") and acc["proxy_id"] in proxies:
                p = proxies[acc["proxy_id"]]
                proxy_text = f"{p['host']}:{p['port']}"
            self.table.setItem(i, 3, QTableWidgetItem(proxy_text))
            status = acc.get("status", "inactive")
            status_item = QTableWidgetItem(status)
            if status == "active":
                status_item.setForeground(Qt.GlobalColor.green)
            else:
                status_item.setForeground(Qt.GlobalColor.gray)
            self.table.setItem(i, 4, status_item)
            has_session = "✓" if acc.get("session_data") else "-"
            self.table.setItem(i, 5, QTableWidgetItem(has_session))

    def _selected_row(self):
        rows = self.table.selectionModel().selectedRows()
        if not rows:
            QMessageBox.warning(self, "선택 없음", "계정을 먼저 선택해주세요.")
            return None
        return rows[0].row()

    def add_account(self):
        proxies = db.get_all_proxies()
        dlg = AddAccountDialog(self, proxies)
        if dlg.exec():
            data = dlg.get_data()
            if not data["username"] or not data["password"]:
                QMessageBox.warning(self, "입력 오류", "아이디와 비밀번호를 입력해주세요.")
                return
            try:
                db.add_account(data["username"], data["password"],
                               data["proxy_id"], data["daily_limit"])
                self.refresh()
            except Exception as e:
                QMessageBox.critical(self, "오류", f"이미 등록된 계정이거나 오류 발생:\n{e}")

    def login_selected(self):
        row = self._selected_row()
        if row is None:
            return
        account_id = int(self.table.item(row, 0).text())
        accounts = db.get_all_accounts()
        acc = next((a for a in accounts if a["id"] == account_id), None)
        if not acc:
            return

        proxy = None
        if acc.get("proxy_id"):
            proxies = {p["id"]: p for p in db.get_all_proxies()}
            proxy = proxies.get(acc["proxy_id"])

        self.status_label.setText("🔄 로그인 중...")
        self.btn_login.setEnabled(False)

        self._login_thread = LoginThread(
            account_id, acc["username"], acc["password"],
            proxy=proxy, session=acc.get("session_data")
        )
        self._login_thread.result.connect(self._on_login_result)
        self._login_thread.start()

    def _on_login_result(self, result: dict, account_id: int):
        self.btn_login.setEnabled(True)
        if result["success"]:
            db.update_account_session(account_id, result["session"], "active")
            self.status_label.setText("✅ 로그인 성공")
            self.status_label.setStyleSheet("color: #27ae60;")
        else:
            db.update_account_session(account_id, None, "inactive")
            self.status_label.setText(f"❌ 로그인 실패: {result['error']}")
            self.status_label.setStyleSheet("color: #e74c3c;")
        self.refresh()

    def logout_selected(self):
        row = self._selected_row()
        if row is None:
            return
        account_id = int(self.table.item(row, 0).text())
        ig.remove_client(account_id)
        db.update_account_session(account_id, None, "inactive")
        self.refresh()

    def delete_selected(self):
        row = self._selected_row()
        if row is None:
            return
        account_id = int(self.table.item(row, 0).text())
        username = self.table.item(row, 1).text()
        reply = QMessageBox.question(
            self, "삭제 확인",
            f"계정 '{username}'을 삭제하시겠습니까?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
        )
        if reply == QMessageBox.StandardButton.Yes:
            ig.remove_client(account_id)
            db.delete_account(account_id)
            self.refresh()
