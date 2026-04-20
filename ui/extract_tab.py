from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QPushButton, QLabel,
    QLineEdit, QSpinBox, QComboBox, QGroupBox, QProgressBar,
    QTextEdit, QCheckBox, QDoubleSpinBox, QRadioButton, QButtonGroup
)
from PyQt6.QtCore import QThread, pyqtSignal
import database as db
import instagram_client as ig


class ExtractThread(QThread):
    progress = pyqtSignal(int, int, str)
    status = pyqtSignal(str)
    finished = pyqtSignal(list)
    error = pyqtSignal(str)

    def __init__(self, account_id, mode, target, count, delay, skip_existing):
        super().__init__()
        self.account_id = account_id
        self.mode = mode
        self.target = target
        self.count = count
        self.delay = delay
        self.skip_existing = skip_existing
        self._running = True

    def run(self):
        client = ig.get_client(self.account_id)
        login_result = client.ensure_login(self.account_id)
        if not login_result["success"]:
            self.error.emit(f"\ub85c\uadf8\uc778 \uc138\uc158 \ubcf5\uad6c \uc2e4\ud328: {login_result['error']}")
            return

        self.status.emit("\uc778\uc2a4\ud0c0\uadf8\ub7a8\uc5d0 \uc5f0\uacb0\ub418\uc5c8\uc2b5\ub2c8\ub2e4. \ub370\uc774\ud130\ub97c \uc870\ud68c\ud558\ub294 \uc911\uc785\ub2c8\ub2e4...")

        def callback(current, total, current_id):
            if current == -1:
                self.error.emit(current_id)
                self._running = False
            elif self._running:
                self.progress.emit(current, total, current_id)

        try:
            if self.mode == "keyword":
                results = client.search_users_by_keyword(
                    self.target, self.count, self.delay, callback
                )
            elif self.mode == "followers":
                results = client.get_followers(
                    self.target, self.count, self.delay, callback
                )
            else:
                results = client.get_following(
                    self.target, self.count, self.delay, callback
                )
        except Exception as e:
            self.error.emit(str(e))
            return

        if not self._running:
            return

        filtered_results = []
        for result in results:
            if result:
                result["source_keyword"] = self.target
                filtered_results.append(result)

        self.finished.emit(filtered_results)

    def stop(self):
        self._running = False


class ExtractTab(QWidget):
    def __init__(self):
        super().__init__()
        self._thread = None
        self._targets_queue = []
        self._build_ui()
        self._refresh_accounts()

    def _build_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 16, 16, 16)
        layout.setSpacing(12)

        title = QLabel("DB \ucd94\ucd9c (\uc2a4\ud06c\ub798\ud551)")
        title.setObjectName("label_title")
        layout.addWidget(title)

        acc_row = QHBoxLayout()
        acc_row.addWidget(QLabel("\uc0ac\uc6a9 \uacc4\uc815:"))
        self.account_combo = QComboBox()
        self.account_combo.setMinimumWidth(200)
        acc_row.addWidget(self.account_combo)
        acc_row.addStretch()
        layout.addLayout(acc_row)

        mode_group = QGroupBox("\ucd94\ucd9c \ubc29\uc2dd")
        mode_layout = QHBoxLayout(mode_group)
        self.mode_keyword = QRadioButton("\ud0a4\uc6cc\ub4dc / \ud574\uc2dc\ud0dc\uadf8")
        self.mode_followers = QRadioButton("\ud314\ub85c\uc6cc \ucd94\ucd9c")
        self.mode_following = QRadioButton("\ud314\ub85c\uc789 \ucd94\ucd9c")
        self.mode_keyword.setChecked(True)
        self.btn_group = QButtonGroup()
        self.btn_group.addButton(self.mode_keyword, 0)
        self.btn_group.addButton(self.mode_followers, 1)
        self.btn_group.addButton(self.mode_following, 2)
        mode_layout.addWidget(self.mode_keyword)
        mode_layout.addWidget(self.mode_followers)
        mode_layout.addWidget(self.mode_following)
        layout.addWidget(mode_group)

        param_group = QGroupBox("\ucd94\ucd9c \uc124\uc815")
        param_layout = QVBoxLayout(param_group)

        target_row = QHBoxLayout()
        target_row.addWidget(QLabel("\ud0a4\uc6cc\ub4dc / \ub300\uc0c1 \uc544\uc774\ub514:"))
        self.target_edit = QLineEdit()
        self.target_edit.setPlaceholderText("\uc608: \uacf5\uad6c\uc608\uace0  \ub610\ub294  target_username")
        target_row.addWidget(self.target_edit)
        param_layout.addLayout(target_row)

        options_row = QHBoxLayout()
        options_row.addWidget(QLabel("\ucd94\ucd9c \uac1c\uc218:"))
        self.count_spin = QSpinBox()
        self.count_spin.setRange(1, 5000)
        self.count_spin.setValue(50)
        self.count_spin.setFixedWidth(80)
        options_row.addWidget(self.count_spin)

        options_row.addSpacing(20)
        options_row.addWidget(QLabel("\ub51c\ub808\uc774 (\ucd08):"))
        self.delay_spin = QDoubleSpinBox()
        self.delay_spin.setRange(1.0, 30.0)
        self.delay_spin.setValue(3.0)
        self.delay_spin.setSingleStep(0.5)
        self.delay_spin.setFixedWidth(70)
        options_row.addWidget(self.delay_spin)

        options_row.addSpacing(20)
        self.skip_check = QCheckBox("\uc774\ubbf8 \uc218\uc9d1\ub41c \uc544\uc774\ub514 \uc0dd\ub7b5")
        self.skip_check.setChecked(True)
        options_row.addWidget(self.skip_check)
        options_row.addStretch()
        param_layout.addLayout(options_row)

        self.keyword_note = QLabel("\u203b \uc27c\ud45c\ub85c \uc5ec\ub7ec \ud0a4\uc6cc\ub4dc \uc785\ub825 \uac00\ub2a5 (\uc608: \uacf5\uad6c\uc608\uace0,\uba39\ubc29\uacf5\uad6c,\uc57c\uc2dd)")
        self.keyword_note.setStyleSheet("color: #888888; font-size: 11px;")
        param_layout.addWidget(self.keyword_note)

        layout.addWidget(param_group)

        btn_row = QHBoxLayout()
        self.btn_start = QPushButton("\u25b6 \ucd94\ucd9c \uc2dc\uc791")
        self.btn_start.setObjectName("btn_primary")
        self.btn_start.clicked.connect(self.start_extract)

        self.btn_stop = QPushButton("\u23f9 \uc911\uc9c0")
        self.btn_stop.clicked.connect(self.stop_extract)
        self.btn_stop.setEnabled(False)

        btn_row.addWidget(self.btn_start)
        btn_row.addWidget(self.btn_stop)
        btn_row.addStretch()
        layout.addLayout(btn_row)

        self.progress_bar = QProgressBar()
        self.progress_bar.setValue(0)
        layout.addWidget(self.progress_bar)

        self.status_label = QLabel("\ub300\uae30 \uc911")
        self.status_label.setStyleSheet("color: #888888;")
        layout.addWidget(self.status_label)

        log_label = QLabel("\ucd94\ucd9c \ub85c\uadf8:")
        layout.addWidget(log_label)
        self.log_edit = QTextEdit()
        self.log_edit.setReadOnly(True)
        self.log_edit.setMaximumHeight(180)
        self.log_edit.setStyleSheet("font-size: 11px;")
        layout.addWidget(self.log_edit)

    def _refresh_accounts(self):
        self.account_combo.clear()
        accounts = db.get_all_accounts()
        active = [a for a in accounts if a.get("status") == "active"]
        if not active:
            self.account_combo.addItem("(\ub85c\uadf8\uc778\ub41c \uacc4\uc815 \uc5c6\uc74c)", None)
        for a in active:
            self.account_combo.addItem(a["username"], a["id"])

    def log(self, msg):
        self.log_edit.append(msg)

    def start_extract(self):
        self._refresh_accounts()
        account_id = self.account_combo.currentData()
        if not account_id:
            self.log("\u274c \uba3c\uc800 \uacc4\uc815 \ud0ed\uc5d0\uc11c \ub85c\uadf8\uc778\ud574\uc8fc\uc138\uc694.")
            return

        raw_target = self.target_edit.text().strip()
        if not raw_target:
            self.log("\u274c \ud0a4\uc6cc\ub4dc \ub610\ub294 \ub300\uc0c1 \uc544\uc774\ub514\ub97c \uc785\ub825\ud574\uc8fc\uc138\uc694.")
            return

        targets = [t.strip() for t in raw_target.split(",") if t.strip()]
        mode_map = {0: "keyword", 1: "followers", 2: "following"}
        mode = mode_map[self.btn_group.checkedId()]

        self._targets_queue = targets
        self._current_target_idx = 0
        self._account_id = account_id
        self._mode = mode
        self._run_next_target()

    def _run_next_target(self):
        if self._current_target_idx >= len(self._targets_queue):
            self.log("\u2705 \uc804\uccb4 \ucd94\ucd9c \uc644\ub8cc!")
            self.status_label.setText("\ubaa8\ub4e0 \ub300\uc0c1 \ucd94\ucd9c\uc774 \ub05d\ub0ac\uc2b5\ub2c8\ub2e4.")
            self.btn_start.setEnabled(True)
            self.btn_stop.setEnabled(False)
            self._thread = None
            return

        target = self._targets_queue[self._current_target_idx]
        count = self.count_spin.value()
        delay = self.delay_spin.value()
        skip = self.skip_check.isChecked()

        self.log(f"\u25b6 \ucd94\ucd9c \uc2dc\uc791: {target} ({self._mode}) [{self._current_target_idx + 1}/{len(self._targets_queue)}]")
        self.status_label.setText("\ub85c\uadf8\uc778 \uc138\uc158 \ud655\uc778 \uc911...")
        self.progress_bar.setValue(0)
        self.progress_bar.setMaximum(count)
        self.btn_start.setEnabled(False)
        self.btn_stop.setEnabled(True)

        self._thread = ExtractThread(self._account_id, self._mode, target, count, delay, skip)
        self._thread.progress.connect(self._on_progress)
        self._thread.status.connect(self._on_status)
        self._thread.finished.connect(self._on_finished)
        self._thread.error.connect(self._on_error)
        self._thread.start()

    def _on_status(self, msg):
        self.status_label.setText(msg)
        self.log(f"\u2139\ufe0f {msg}")

    def _on_progress(self, current, total, current_id):
        self.progress_bar.setValue(current)
        self.status_label.setText(f"\uc218\uc9d1 \uc911: {current}/{total}  ({current_id})")
        if current_id:
            self.log(f"  [{current}/{total}] @{current_id}")

    def _on_finished(self, results):
        saved = 0
        for user in results:
            try:
                if self.skip_check.isChecked() and db.get_users(search=user["instagram_id"], limit=1)[1] > 0:
                    continue
                db.insert_user(user)
                saved += 1
            except Exception:
                pass

        total_in_db = db.get_user_count()
        if not results:
            self.log("\u26a0\ufe0f \uc870\ud68c \uacb0\uacfc\uac00 \uc5c6\uc2b5\ub2c8\ub2e4. \ud0a4\uc6cc\ub4dc/\ub300\uc0c1 \uc544\uc774\ub514 \ub610\ub294 \ub85c\uadf8\uc778 \uc0c1\ud0dc\ub97c \ub2e4\uc2dc \ud655\uc778\ud574\uc8fc\uc138\uc694.")
        self.log(f"\u2705 \uc800\uc7a5 \uc644\ub8cc: {saved}\uba85 / DB \ucd1d {total_in_db}\uba85")
        self.status_label.setText(f"\uc644\ub8cc: {saved}\uba85 \uc800\uc7a5\ub428")
        self._current_target_idx += 1
        self._run_next_target()

    def _on_error(self, msg):
        self.log(f"\u274c \uc624\ub958: {msg}")
        self.status_label.setText("\uc624\ub958\ub85c \uc911\ub2e8\ub428")
        self.btn_start.setEnabled(True)
        self.btn_stop.setEnabled(False)
        self._thread = None

    def stop_extract(self):
        if self._thread:
            self._thread.stop()
            self._thread.quit()
        self.log("\u23f9 \uc0ac\uc6a9\uc790\uac00 \uc911\uc9c0\ud588\uc2b5\ub2c8\ub2e4.")
        self.status_label.setText("\uc0ac\uc6a9\uc790 \uc911\uc9c0")
        self.btn_start.setEnabled(True)
        self.btn_stop.setEnabled(False)
        self._targets_queue = []
