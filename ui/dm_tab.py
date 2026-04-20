from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QPushButton, QLabel,
    QComboBox, QGroupBox, QTextEdit, QProgressBar, QSpinBox,
    QCheckBox, QMessageBox, QDoubleSpinBox, QLineEdit
)
from PyQt6.QtCore import QThread, pyqtSignal, Qt
import time
import random
import database as db
import instagram_client as ig


class DMThread(QThread):
    progress = pyqtSignal(int, int, str, bool, str)  # current, total, username, success, msg
    status = pyqtSignal(str)
    finished = pyqtSignal(int, int)  # sent, failed

    def __init__(self, targets, account_cycles, template_id, message_template,
                 delay_min, delay_max, skip_sent):
        super().__init__()
        self.targets = targets
        self.account_cycles = account_cycles  # list of (account_id, daily_limit)
        self.template_id = template_id
        self.message_template = message_template
        self.delay_min = delay_min
        self.delay_max = delay_max
        self.skip_sent = skip_sent
        self._running = True

    def run(self):
        sent = 0
        failed = 0
        acc_idx = 0
        acc_sent_today = {}

        for i, user in enumerate(self.targets):
            if not self._running:
                break

            instagram_id = user["instagram_id"]

            if self.skip_sent and db.is_already_sent(instagram_id):
                self.progress.emit(i + 1, len(self.targets), instagram_id, True, "이미 발송됨 (스킵)")
                continue

            # Find available account
            account_id = None
            for attempt in range(len(self.account_cycles)):
                cand_id, daily_limit = self.account_cycles[(acc_idx + attempt) % len(self.account_cycles)]
                today_count = db.get_today_sent_count(cand_id) + acc_sent_today.get(cand_id, 0)
                if today_count < daily_limit:
                    account_id = cand_id
                    acc_idx = (acc_idx + attempt + 1) % len(self.account_cycles)
                    break

            if not account_id:
                self.progress.emit(i + 1, len(self.targets), instagram_id,
                                   False, "모든 계정이 오늘 한도 초과")
                failed += 1
                continue

            client = ig.get_client(account_id)
            self.status.emit(f"@{instagram_id} 발송 전 로그인 상태 확인 중")
            login_result = client.ensure_login(account_id)
            if not login_result["success"]:
                failed += 1
                error_msg = f"로그인 세션 복구 실패: {login_result['error']}"
                db.log_dm(instagram_id, account_id, self.template_id, "failed", error_msg)
                self.progress.emit(i + 1, len(self.targets), instagram_id, False, error_msg)
                continue

            # Prepare message
            message = self.message_template.replace("{username}", instagram_id)
            message = message.replace("{nickname}", user.get("nickname", instagram_id))
            result = client.send_dm(instagram_id, message)

            if result["success"]:
                sent += 1
                acc_sent_today[account_id] = acc_sent_today.get(account_id, 0) + 1
                db.log_dm(instagram_id, account_id, self.template_id, "sent")
                self.progress.emit(i + 1, len(self.targets), instagram_id, True, "발송 성공")
            else:
                failed += 1
                if "로그인이 만료" in result["error"] or "로그인되지" in result["error"]:
                    db.update_account_session(account_id, None, "inactive")
                    ig.remove_client(account_id)
                db.log_dm(instagram_id, account_id, self.template_id, "failed", result["error"])
                self.progress.emit(i + 1, len(self.targets), instagram_id, False, result["error"])

            delay = random.uniform(self.delay_min, self.delay_max)
            for _ in range(int(delay * 10)):
                if not self._running:
                    break
                time.sleep(0.1)

        self.finished.emit(sent, failed)

    def stop(self):
        self._running = False


class DMTab(QWidget):
    def __init__(self):
        super().__init__()
        self._thread = None
        self._build_ui()
        self._refresh_data()

    def _build_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 16, 16, 16)
        layout.setSpacing(12)

        title = QLabel("DM 발송")
        title.setObjectName("label_title")
        layout.addWidget(title)

        top_row = QHBoxLayout()

        # Left: Settings
        left_group = QGroupBox("발송 설정")
        left_layout = QVBoxLayout(left_group)

        # Account
        acc_row = QHBoxLayout()
        acc_row.addWidget(QLabel("발송 계정:"))
        self.account_combo = QComboBox()
        self.account_combo.setMinimumWidth(180)
        acc_row.addWidget(self.account_combo)
        self.btn_refresh_acc = QPushButton("↺")
        self.btn_refresh_acc.setFixedWidth(30)
        self.btn_refresh_acc.clicked.connect(self._refresh_data)
        acc_row.addWidget(self.btn_refresh_acc)
        left_layout.addLayout(acc_row)

        # Template
        tmpl_row = QHBoxLayout()
        tmpl_row.addWidget(QLabel("DM 템플릿:"))
        self.template_combo = QComboBox()
        self.template_combo.setMinimumWidth(180)
        self.template_combo.currentIndexChanged.connect(self._on_template_changed)
        tmpl_row.addWidget(self.template_combo)
        left_layout.addLayout(tmpl_row)

        # Delay
        delay_row = QHBoxLayout()
        delay_row.addWidget(QLabel("딜레이 (초):"))
        self.delay_min = QDoubleSpinBox()
        self.delay_min.setRange(10.0, 600.0)
        self.delay_min.setValue(90.0)
        self.delay_min.setSingleStep(10.0)
        self.delay_min.setFixedWidth(80)
        delay_row.addWidget(self.delay_min)
        delay_row.addWidget(QLabel("~"))
        self.delay_max = QDoubleSpinBox()
        self.delay_max.setRange(20.0, 900.0)
        self.delay_max.setValue(180.0)
        self.delay_max.setSingleStep(10.0)
        self.delay_max.setFixedWidth(80)
        delay_row.addWidget(self.delay_max)
        left_layout.addLayout(delay_row)

        self.skip_sent_check = QCheckBox("이미 발송된 계정 건너뛰기")
        self.skip_sent_check.setChecked(True)
        left_layout.addWidget(self.skip_sent_check)

        safety_hint = QLabel("권장: 1회 5~10명 이하, 딜레이 90~180초 이상으로 천천히 발송")
        safety_hint.setStyleSheet("color: #6b7a90; font-size: 11px;")
        left_layout.addWidget(safety_hint)

        # Target filter
        filter_row = QHBoxLayout()
        filter_row.addWidget(QLabel("대상 필터:"))
        self.filter_edit = QLineEdit()
        self.filter_edit.setPlaceholderText("키워드 필터 (비워두면 전체)")
        filter_row.addWidget(self.filter_edit)
        left_layout.addLayout(filter_row)

        top_row.addWidget(left_group, 1)

        # Right: Message preview
        right_group = QGroupBox("메시지 내용 미리보기")
        right_layout = QVBoxLayout(right_group)
        self.msg_preview = QTextEdit()
        self.msg_preview.setReadOnly(True)
        self.msg_preview.setMaximumHeight(140)
        right_layout.addWidget(self.msg_preview)
        hint = QLabel("{username} = 아이디,  {nickname} = 닉네임 으로 자동 치환됩니다.")
        hint.setStyleSheet("color: #888888; font-size: 11px;")
        right_layout.addWidget(hint)
        top_row.addWidget(right_group, 1)

        layout.addLayout(top_row)

        # Queue info
        queue_row = QHBoxLayout()
        self.queue_label = QLabel("발송 대상: 0명")
        self.queue_label.setStyleSheet("font-size: 13px;")
        self.btn_load_queue = QPushButton("대상 불러오기")
        self.btn_load_queue.clicked.connect(self.load_queue)
        queue_row.addWidget(self.queue_label)
        queue_row.addWidget(self.btn_load_queue)
        queue_row.addStretch()
        layout.addLayout(queue_row)

        # Action buttons
        btn_row = QHBoxLayout()
        self.btn_send = QPushButton("▶ DM 발송 시작")
        self.btn_send.setObjectName("btn_primary")
        self.btn_send.setMinimumHeight(36)
        self.btn_send.clicked.connect(self.start_sending)

        self.btn_stop = QPushButton("⏹ 발송 중지")
        self.btn_stop.clicked.connect(self.stop_sending)
        self.btn_stop.setEnabled(False)

        btn_row.addWidget(self.btn_send)
        btn_row.addWidget(self.btn_stop)
        btn_row.addStretch()
        layout.addLayout(btn_row)

        # Progress
        self.progress_bar = QProgressBar()
        self.progress_bar.setValue(0)
        layout.addWidget(self.progress_bar)

        # Stats
        stats_row = QHBoxLayout()
        self.sent_label = QLabel("발송: 0")
        self.sent_label.setStyleSheet("color: #27ae60; font-weight: bold;")
        self.failed_label = QLabel("실패: 0")
        self.failed_label.setStyleSheet("color: #e74c3c; font-weight: bold;")
        self.current_label = QLabel("현재: -")
        stats_row.addWidget(self.sent_label)
        stats_row.addWidget(self.failed_label)
        stats_row.addStretch()
        stats_row.addWidget(self.current_label)
        layout.addLayout(stats_row)

        # Log
        layout.addWidget(QLabel("발송 로그:"))
        self.log_edit = QTextEdit()
        self.log_edit.setReadOnly(True)
        layout.addWidget(self.log_edit)

        self._targets = []
        self._sent_count = 0
        self._failed_count = 0

    def _refresh_data(self):
        self.account_combo.clear()
        accounts = db.get_all_accounts()
        active = [a for a in accounts if a.get("status") == "active"]
        if not active:
            self.account_combo.addItem("(로그인된 계정 없음)", None)
        for a in active:
            self.account_combo.addItem(
                f"{a['username']} (한도: {a['daily_limit']}/일)", a["id"]
            )

        self.template_combo.clear()
        templates = db.get_templates()
        if not templates:
            self.template_combo.addItem("(템플릿 없음)", None)
        for t in templates:
            self.template_combo.addItem(t["name"], t["id"])
        self._on_template_changed()

    def _on_template_changed(self):
        tid = self.template_combo.currentData()
        if not tid:
            self.msg_preview.clear()
            return
        templates = {t["id"]: t for t in db.get_templates()}
        t = templates.get(tid)
        if t:
            preview = t["content"].replace("{username}", "@example_user")
            preview = preview.replace("{nickname}", "홍길동")
            self.msg_preview.setText(preview)

    def load_queue(self):
        search = self.filter_edit.text().strip()
        not_sent = self.skip_sent_check.isChecked()
        users, total = db.get_users(search=search, not_sent=not_sent, limit=10000)
        self._targets = users
        self.queue_label.setText(f"발송 대상: {len(users)}명")
        self.log(f"📋 대상 불러오기: {len(users)}명")

    def log(self, msg):
        self.log_edit.append(msg)

    def start_sending(self):
        if not self._targets:
            self.load_queue()
        if not self._targets:
            QMessageBox.warning(self, "대상 없음", "먼저 '대상 불러오기'를 눌러주세요.")
            return

        account_id = self.account_combo.currentData()
        if not account_id:
            QMessageBox.warning(self, "계정 없음", "계정 탭에서 먼저 로그인해주세요.")
            return

        template_id = self.template_combo.currentData()
        if not template_id:
            QMessageBox.warning(self, "템플릿 없음", "설정 탭에서 DM 템플릿을 먼저 등록해주세요.")
            return

        templates = {t["id"]: t for t in db.get_templates()}
        message = templates[template_id]["content"]
        accounts = db.get_all_accounts()
        active_accounts = [
            (a["id"], min(a["daily_limit"], 10))
            for a in accounts
            if a.get("status") == "active" and a["id"] == account_id
        ]

        if not active_accounts:
            QMessageBox.warning(self, "계정 없음", "선택한 계정이 로그인 상태가 아닙니다. 계정 탭에서 다시 로그인해주세요.")
            return

        if self.delay_min.value() > self.delay_max.value():
            QMessageBox.warning(self, "딜레이 오류", "최소 딜레이가 최대 딜레이보다 클 수 없습니다.")
            return

        self._sent_count = 0
        self._failed_count = 0
        self.progress_bar.setValue(0)
        self.progress_bar.setMaximum(len(self._targets))
        self.btn_send.setEnabled(False)
        self.btn_stop.setEnabled(True)
        self.log(f"▶ 발송 시작: {len(self._targets)}명 대상")

        self._thread = DMThread(
            targets=self._targets,
            account_cycles=active_accounts,
            template_id=template_id,
            message_template=message,
            delay_min=self.delay_min.value(),
            delay_max=self.delay_max.value(),
            skip_sent=self.skip_sent_check.isChecked()
        )
        self._thread.progress.connect(self._on_progress)
        self._thread.status.connect(self._on_status)
        self._thread.finished.connect(self._on_finished)
        self._thread.start()

    def _on_status(self, msg):
        self.current_label.setText(f"현재: {msg}")

    def _on_progress(self, current, total, username, success, msg):
        self.progress_bar.setValue(current)
        self.current_label.setText(f"현재: @{username}")
        if success:
            self._sent_count += 1
            icon = "✅"
        else:
            self._failed_count += 1
            icon = "❌"
        self.sent_label.setText(f"발송: {self._sent_count}")
        self.failed_label.setText(f"실패: {self._failed_count}")
        self.log(f"{icon} [{current}/{total}] @{username} — {msg}")

    def _on_finished(self, sent, failed):
        self.btn_send.setEnabled(True)
        self.btn_stop.setEnabled(False)
        self.log(f"🏁 발송 완료: 성공 {sent}건 / 실패 {failed}건")

    def stop_sending(self):
        if self._thread:
            self._thread.stop()
        self.btn_send.setEnabled(True)
        self.btn_stop.setEnabled(False)
        self.log("⏹ 사용자가 발송을 중지했습니다.")
