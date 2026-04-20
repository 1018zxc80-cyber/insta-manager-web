from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QPushButton, QLabel,
    QTableWidget, QTableWidgetItem, QLineEdit, QTextEdit,
    QGroupBox, QHeaderView, QMessageBox, QDialog, QFormLayout,
    QSpinBox, QComboBox, QSplitter
)
from PyQt6.QtCore import Qt
import database as db


class AddProxyDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("프록시 추가")
        self.setMinimumWidth(360)
        layout = QFormLayout(self)
        layout.setSpacing(10)

        self.host = QLineEdit()
        self.host.setPlaceholderText("예: 123.45.67.89")
        layout.addRow("호스트:", self.host)

        self.port = QSpinBox()
        self.port.setRange(1, 65535)
        self.port.setValue(8080)
        layout.addRow("포트:", self.port)

        self.username = QLineEdit()
        self.username.setPlaceholderText("(선택)")
        layout.addRow("아이디:", self.username)

        self.password = QLineEdit()
        self.password.setEchoMode(QLineEdit.EchoMode.Password)
        self.password.setPlaceholderText("(선택)")
        layout.addRow("비밀번호:", self.password)

        self.protocol = QComboBox()
        self.protocol.addItems(["http", "https", "socks5"])
        layout.addRow("프로토콜:", self.protocol)

        btn_row = QHBoxLayout()
        btn_ok = QPushButton("추가")
        btn_ok.setObjectName("btn_primary")
        btn_ok.clicked.connect(self.accept)
        btn_cancel = QPushButton("취소")
        btn_cancel.clicked.connect(self.reject)
        btn_row.addWidget(btn_ok)
        btn_row.addWidget(btn_cancel)
        layout.addRow(btn_row)

    def get_data(self):
        return {
            "host": self.host.text().strip(),
            "port": self.port.value(),
            "username": self.username.text().strip(),
            "password": self.password.text(),
            "protocol": self.protocol.currentText()
        }


class SettingsTab(QWidget):
    def __init__(self):
        super().__init__()
        self._build_ui()
        self.refresh()

    def _build_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 16, 16, 16)
        layout.setSpacing(12)

        title = QLabel("설정")
        title.setObjectName("label_title")
        layout.addWidget(title)

        splitter = QSplitter(Qt.Orientation.Horizontal)

        # ─── Left: DM Templates ───────────────────────────────────
        left = QWidget()
        left_layout = QVBoxLayout(left)
        left_layout.setContentsMargins(0, 0, 8, 0)

        tmpl_group = QGroupBox("DM 템플릿 관리")
        tmpl_vlay = QVBoxLayout(tmpl_group)

        tmpl_btn_row = QHBoxLayout()
        self.btn_new_tmpl = QPushButton("+ 새 템플릿")
        self.btn_new_tmpl.setObjectName("btn_primary")
        self.btn_new_tmpl.clicked.connect(self.new_template)
        self.btn_save_tmpl = QPushButton("💾 저장")
        self.btn_save_tmpl.setObjectName("btn_success")
        self.btn_save_tmpl.clicked.connect(self.save_template)
        self.btn_delete_tmpl = QPushButton("삭제")
        self.btn_delete_tmpl.setObjectName("btn_danger")
        self.btn_delete_tmpl.clicked.connect(self.delete_template)
        tmpl_btn_row.addWidget(self.btn_new_tmpl)
        tmpl_btn_row.addWidget(self.btn_save_tmpl)
        tmpl_btn_row.addWidget(self.btn_delete_tmpl)
        tmpl_vlay.addLayout(tmpl_btn_row)

        self.tmpl_list = QTableWidget()
        self.tmpl_list.setColumnCount(2)
        self.tmpl_list.setHorizontalHeaderLabels(["ID", "템플릿 이름"])
        self.tmpl_list.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        self.tmpl_list.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.tmpl_list.verticalHeader().setVisible(False)
        self.tmpl_list.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.tmpl_list.setMaximumHeight(180)
        self.tmpl_list.clicked.connect(self._on_template_selected)
        tmpl_vlay.addWidget(self.tmpl_list)

        tmpl_vlay.addWidget(QLabel("템플릿 이름:"))
        self.tmpl_name_edit = QLineEdit()
        self.tmpl_name_edit.setPlaceholderText("예: 공구 DM 1차")
        tmpl_vlay.addWidget(self.tmpl_name_edit)

        tmpl_vlay.addWidget(QLabel("내용: ({username}=아이디, {nickname}=닉네임)"))
        self.tmpl_content_edit = QTextEdit()
        self.tmpl_content_edit.setPlaceholderText(
            "안녕하세요 {nickname}님!\n저희 공구 소식 전해드려요 :)"
        )
        tmpl_vlay.addWidget(self.tmpl_content_edit)

        left_layout.addWidget(tmpl_group)
        splitter.addWidget(left)

        # ─── Right: Proxy Management ──────────────────────────────
        right = QWidget()
        right_layout = QVBoxLayout(right)
        right_layout.setContentsMargins(8, 0, 0, 0)

        proxy_group = QGroupBox("프록시 관리")
        proxy_vlay = QVBoxLayout(proxy_group)

        proxy_btn_row = QHBoxLayout()
        self.btn_add_proxy = QPushButton("+ 프록시 추가")
        self.btn_add_proxy.setObjectName("btn_primary")
        self.btn_add_proxy.clicked.connect(self.add_proxy)
        self.btn_del_proxy = QPushButton("삭제")
        self.btn_del_proxy.setObjectName("btn_danger")
        self.btn_del_proxy.clicked.connect(self.delete_proxy)
        proxy_btn_row.addWidget(self.btn_add_proxy)
        proxy_btn_row.addWidget(self.btn_del_proxy)
        proxy_btn_row.addStretch()
        proxy_vlay.addLayout(proxy_btn_row)

        self.proxy_table = QTableWidget()
        self.proxy_table.setColumnCount(5)
        self.proxy_table.setHorizontalHeaderLabels(["ID", "호스트", "포트", "프로토콜", "인증"])
        self.proxy_table.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        self.proxy_table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.proxy_table.verticalHeader().setVisible(False)
        self.proxy_table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        proxy_vlay.addWidget(self.proxy_table)

        note = QLabel(
            "💡 프록시 설정 후 계정 추가 시 연결할 수 있습니다.\n"
            "Instagram은 IP 기반 제한이 있으므로 계정당 하나의 프록시를 권장합니다."
        )
        note.setStyleSheet("color: #888888; font-size: 11px;")
        note.setWordWrap(True)
        proxy_vlay.addWidget(note)

        right_layout.addWidget(proxy_group)

        # Tips box
        tips_group = QGroupBox("운영 가이드")
        tips_layout = QVBoxLayout(tips_group)
        tips = QLabel(
            "• 계정당 하루 DM 발송 권장량: 30~50건\n"
            "• 딜레이는 최소 10초 이상 설정 권장\n"
            "• 동일한 IP에서 여러 계정 사용 시 차단 위험\n"
            "• 신규 계정은 하루 10~20건으로 시작\n"
            "• 발송 내용은 자주 변경하여 패턴 탐지 방지"
        )
        tips.setStyleSheet("color: #aaaaaa; font-size: 12px; line-height: 1.6;")
        tips.setWordWrap(True)
        tips_layout.addWidget(tips)
        right_layout.addWidget(tips_group)

        splitter.addWidget(right)
        layout.addWidget(splitter)

        self._editing_template_id = None

    def refresh(self):
        self._refresh_templates()
        self._refresh_proxies()

    def _refresh_templates(self):
        templates = db.get_templates()
        self.tmpl_list.setRowCount(len(templates))
        for i, t in enumerate(templates):
            self.tmpl_list.setItem(i, 0, QTableWidgetItem(str(t["id"])))
            self.tmpl_list.setItem(i, 1, QTableWidgetItem(t["name"]))
        self._tmpl_data = {t["id"]: t for t in templates}

    def _refresh_proxies(self):
        proxies = db.get_all_proxies()
        self.proxy_table.setRowCount(len(proxies))
        for i, p in enumerate(proxies):
            self.proxy_table.setItem(i, 0, QTableWidgetItem(str(p["id"])))
            self.proxy_table.setItem(i, 1, QTableWidgetItem(p["host"]))
            self.proxy_table.setItem(i, 2, QTableWidgetItem(str(p["port"])))
            self.proxy_table.setItem(i, 3, QTableWidgetItem(p.get("protocol", "http")))
            has_auth = "있음" if p.get("username") else "없음"
            self.proxy_table.setItem(i, 4, QTableWidgetItem(has_auth))

    def _on_template_selected(self, index):
        row = index.row()
        tid_item = self.tmpl_list.item(row, 0)
        if not tid_item:
            return
        tid = int(tid_item.text())
        t = self._tmpl_data.get(tid)
        if t:
            self._editing_template_id = tid
            self.tmpl_name_edit.setText(t["name"])
            self.tmpl_content_edit.setText(t["content"])

    def new_template(self):
        self._editing_template_id = None
        self.tmpl_name_edit.clear()
        self.tmpl_content_edit.clear()
        self.tmpl_name_edit.setFocus()

    def save_template(self):
        name = self.tmpl_name_edit.text().strip()
        content = self.tmpl_content_edit.toPlainText().strip()
        if not name or not content:
            QMessageBox.warning(self, "입력 오류", "이름과 내용을 입력해주세요.")
            return
        if self._editing_template_id:
            db.update_template(self._editing_template_id, name, content)
        else:
            db.add_template(name, content)
            self._editing_template_id = None
        self._refresh_templates()

    def delete_template(self):
        if not self._editing_template_id:
            QMessageBox.warning(self, "선택 없음", "삭제할 템플릿을 목록에서 선택해주세요.")
            return
        reply = QMessageBox.question(
            self, "삭제 확인", "이 템플릿을 삭제하시겠습니까?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
        )
        if reply == QMessageBox.StandardButton.Yes:
            db.delete_template(self._editing_template_id)
            self._editing_template_id = None
            self.tmpl_name_edit.clear()
            self.tmpl_content_edit.clear()
            self._refresh_templates()

    def add_proxy(self):
        dlg = AddProxyDialog(self)
        if dlg.exec():
            data = dlg.get_data()
            if not data["host"]:
                QMessageBox.warning(self, "입력 오류", "호스트를 입력해주세요.")
                return
            db.add_proxy(data["host"], data["port"],
                         data["username"], data["password"], data["protocol"])
            self._refresh_proxies()

    def delete_proxy(self):
        rows = self.proxy_table.selectionModel().selectedRows()
        if not rows:
            QMessageBox.warning(self, "선택 없음", "삭제할 프록시를 선택해주세요.")
            return
        row = rows[0].row()
        pid = int(self.proxy_table.item(row, 0).text())
        db.delete_proxy(pid)
        self._refresh_proxies()
