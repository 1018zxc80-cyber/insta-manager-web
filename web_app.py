import argparse
import json
import mimetypes
import os
import threading
import time
import uuid
from datetime import datetime
from http import HTTPStatus
from http.cookies import SimpleCookie
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

import auth
import database as db
import instagram_client as ig


BASE_DIR = Path(__file__).resolve().parent
WEB_DIR = BASE_DIR / "web"
STATIC_DIR = WEB_DIR / "static"
TEMPLATE_DIR = WEB_DIR / "templates"
SESSION_COOKIE = "insta_manager_session"


class TaskStore:
    def __init__(self):
        self._tasks = {}
        self._lock = threading.Lock()

    def create(self, kind: str, meta: dict, owner_id: int) -> str:
        task_id = uuid.uuid4().hex[:12]
        with self._lock:
            self._tasks[task_id] = {
                "id": task_id,
                "kind": kind,
                "owner_id": owner_id,
                "meta": meta,
                "status": "queued",
                "message": "",
                "progress": {"current": 0, "total": 0},
                "logs": [],
                "result": {},
                "created_at": time.strftime("%Y-%m-%d %H:%M:%S"),
            }
        return task_id

    def get(self, task_id: str):
        with self._lock:
            task = self._tasks.get(task_id)
            return json.loads(json.dumps(task)) if task else None

    def list_for_user(self, user: dict):
        with self._lock:
            items = list(self._tasks.values())
        if user["role"] == "admin":
            visible = items
        else:
            visible = [item for item in items if item["owner_id"] == user["id"]]
        visible.sort(key=lambda item: item["created_at"], reverse=True)
        return json.loads(json.dumps(visible[:20]))

    def update(self, task_id: str, **fields):
        with self._lock:
            task = self._tasks.get(task_id)
            if not task:
                return
            task.update(fields)

    def set_progress(self, task_id: str, current: int, total: int, message: str = ""):
        with self._lock:
            task = self._tasks.get(task_id)
            if not task:
                return
            task["progress"] = {"current": current, "total": total}
            if message:
                task["message"] = message

    def log(self, task_id: str, message: str):
        with self._lock:
            task = self._tasks.get(task_id)
            if not task:
                return
            task["logs"].append(message)
            task["logs"] = task["logs"][-200:]


TASKS = TaskStore()


def json_ok(data=None, status=HTTPStatus.OK):
    payload = {"ok": True, "data": data}
    return status, json.dumps(payload, ensure_ascii=False).encode("utf-8")


def json_error(message: str, status=HTTPStatus.BAD_REQUEST):
    payload = {"ok": False, "error": message}
    return status, json.dumps(payload, ensure_ascii=False).encode("utf-8")


def read_json(handler: BaseHTTPRequestHandler):
    length = int(handler.headers.get("Content-Length", "0") or 0)
    raw = handler.rfile.read(length) if length else b"{}"
    if not raw:
        return {}
    return json.loads(raw.decode("utf-8"))


def bool_param(value, default=False):
    if value is None:
        return default
    if isinstance(value, bool):
        return value
    return str(value).lower() in {"1", "true", "yes", "on"}


def list_active_accounts():
    return [a for a in db.get_all_accounts() if a.get("status") == "active"]


def task_visible_to_user(task: dict, user: dict):
    return bool(task) and (user["role"] == "admin" or task["owner_id"] == user["id"])


def perform_extract(task_id: str, account_id: int, mode: str, target: str, count: int, delay: float):
    TASKS.update(task_id, status="running", message="로그인 세션 확인 중...")
    client = ig.get_client(account_id)
    login_result = client.ensure_login(account_id)
    if not login_result["success"]:
        TASKS.log(task_id, f"로그인 실패: {login_result['error']}")
        TASKS.update(task_id, status="failed", message=login_result["error"])
        return

    TASKS.log(task_id, f"추출 시작: {target} ({mode})")
    TASKS.update(task_id, message="인스타그램 연결 완료")

    def callback(current, total, current_id):
        if current == -1:
            TASKS.log(task_id, f"오류: {current_id}")
            TASKS.update(task_id, status="failed", message=current_id)
        else:
            TASKS.set_progress(task_id, current, total, f"{current}/{total}")
            if current_id:
                TASKS.log(task_id, f"[{current}/{total}] @{current_id}")

    try:
        if mode == "keyword":
            results = client.search_users_by_keyword(target, count, delay, callback)
        elif mode == "followers":
            results = client.get_followers(target, count, delay, callback)
        else:
            results = client.get_following(target, count, delay, callback)
    except Exception as exc:
        TASKS.log(task_id, f"예외: {exc}")
        TASKS.update(task_id, status="failed", message=str(exc))
        return

    if TASKS.get(task_id)["status"] == "failed":
        return

    saved = 0
    for user in results:
        if not user:
            continue
        user["source_keyword"] = target
        db.insert_user(user)
        saved += 1

    TASKS.log(task_id, f"저장 완료: {saved}명")
    TASKS.update(
        task_id,
        status="completed",
        message=f"{saved}명 저장됨",
        result={"saved": saved, "total_in_db": db.get_user_count()},
    )


def perform_dm(
    task_id: str,
    account_id: int,
    template_id: int,
    search: str,
    skip_sent: bool,
    limit: int,
    delay_min: float,
    delay_max: float,
):
    TASKS.update(task_id, status="running", message="대상 불러오는 중...")

    template = db.get_template(template_id)
    if not template:
        TASKS.update(task_id, status="failed", message="템플릿을 찾을 수 없습니다.")
        return

    users, _ = db.get_users(search=search, not_sent=skip_sent, limit=limit)
    if not users:
        TASKS.update(task_id, status="failed", message="발송 대상이 없습니다.")
        return

    account = db.get_account(account_id)
    if not account or account.get("status") != "active":
        TASKS.update(task_id, status="failed", message="선택한 계정이 로그인 상태가 아닙니다.")
        return

    cap = min(int(account.get("daily_limit") or 10), 10)
    sent = 0
    failed = 0
    current_sent_today = db.get_today_sent_count(account_id)

    for idx, user in enumerate(users, start=1):
        if current_sent_today + sent >= cap:
            msg = f"오늘 보수적 한도({cap}건)에 도달했습니다."
            TASKS.log(task_id, msg)
            TASKS.update(
                task_id,
                status="completed",
                message=msg,
                result={"sent": sent, "failed": failed, "stopped_by_limit": True},
            )
            return

        instagram_id = user["instagram_id"]
        TASKS.set_progress(task_id, idx - 1, len(users), f"@{instagram_id} 로그인 상태 확인 중")
        client = ig.get_client(account_id)
        login_result = client.ensure_login(account_id)
        if not login_result["success"]:
            error_msg = f"로그인 세션 복구 실패: {login_result['error']}"
            db.log_dm(instagram_id, account_id, template_id, "failed", error_msg)
            TASKS.log(task_id, f"@{instagram_id} {error_msg}")
            TASKS.update(task_id, status="failed", message=error_msg)
            return

        message = template["content"].replace("{username}", instagram_id)
        message = message.replace("{nickname}", user.get("nickname", instagram_id))
        result = client.send_dm(instagram_id, message)
        TASKS.set_progress(task_id, idx, len(users), f"@{instagram_id}")

        if result["success"]:
            sent += 1
            db.log_dm(instagram_id, account_id, template_id, "sent")
            TASKS.log(task_id, f"[{idx}/{len(users)}] @{instagram_id} 발송 성공")
        else:
            failed += 1
            if "로그인이 만료" in result["error"] or "로그인되지" in result["error"]:
                db.update_account_session(account_id, None, "inactive")
                ig.remove_client(account_id)
            db.log_dm(instagram_id, account_id, template_id, "failed", result["error"])
            TASKS.log(task_id, f"[{idx}/{len(users)}] @{instagram_id} {result['error']}")
            if "로그인이 만료" in result["error"]:
                TASKS.update(task_id, status="failed", message=result["error"])
                return

        if idx < len(users):
            time.sleep(max(delay_min, min(delay_max, delay_min + (delay_max - delay_min) * 0.5)))

    TASKS.update(
        task_id,
        status="completed",
        message="발송 작업 완료",
        result={"sent": sent, "failed": failed},
    )


def start_task(kind: str, meta: dict, owner_id: int, target, args: tuple):
    task_id = TASKS.create(kind, meta, owner_id)
    thread = threading.Thread(target=target, args=(task_id, *args), daemon=True)
    thread.start()
    return task_id


class InstaWebHandler(BaseHTTPRequestHandler):
    server_version = "InstaManagerWeb/2.0"

    def do_GET(self):
        parsed = urlparse(self.path)
        path = parsed.path

        if path == "/" or path == "/index.html":
            return self._serve_file(TEMPLATE_DIR / "index.html", "text/html; charset=utf-8")
        if path.startswith("/static/"):
            target = STATIC_DIR / path.removeprefix("/static/")
            mime = mimetypes.guess_type(str(target))[0] or "application/octet-stream"
            return self._serve_file(target, mime)
        if path == "/healthz":
            return self._send_json(*json_ok({"status": "ok", "time": datetime.utcnow().isoformat()}))
        if path == "/api/auth/me":
            user = self._require_auth()
            if not user:
                return
            return self._send_json(*json_ok({"user": auth.safe_user(user)}))

        user = self._require_auth()
        if not user:
            return

        if path == "/api/overview":
            data = {
                "accounts": len(db.get_all_accounts()),
                "active_accounts": len(list_active_accounts()),
                "users": db.get_user_count(),
                "templates": len(db.get_templates()),
                "proxies": len(db.get_all_proxies()),
                "history": len(db.get_history(limit=5000)),
                "web_users": len(db.list_web_users()),
            }
            return self._send_json(*json_ok(data))
        if path == "/api/accounts":
            return self._send_json(*json_ok(db.get_all_accounts()))
        if path == "/api/proxies":
            return self._send_json(*json_ok(db.get_all_proxies()))
        if path == "/api/templates":
            return self._send_json(*json_ok(db.get_templates()))
        if path == "/api/admin/users":
            if not self._require_admin(user):
                return
            return self._send_json(*json_ok([auth.safe_user(item) for item in db.list_web_users()]))
        if path == "/api/tasks":
            return self._send_json(*json_ok(TASKS.list_for_user(user)))
        if path == "/api/users":
            qs = parse_qs(parsed.query)
            search = qs.get("search", [""])[0]
            not_sent = bool_param(qs.get("not_sent", ["0"])[0])
            limit = min(int(qs.get("limit", ["500"])[0]), 5000)
            users, total = db.get_users(search=search, not_sent=not_sent, limit=limit)
            return self._send_json(*json_ok({"items": users, "total": total}))
        if path == "/api/history":
            qs = parse_qs(parsed.query)
            search = qs.get("search", [""])[0].lower()
            status = qs.get("status", ["all"])[0]
            records = db.get_history(limit=2000)
            filtered = []
            for item in records:
                if search and search not in (item.get("instagram_id") or "").lower():
                    continue
                if status != "all" and item.get("status") != status:
                    continue
                filtered.append(item)
            return self._send_json(*json_ok(filtered))
        if path.startswith("/api/tasks/"):
            task_id = path.split("/")[-1]
            task = TASKS.get(task_id)
            if not task or not task_visible_to_user(task, user):
                return self._send_json(*json_error("작업을 찾을 수 없습니다.", HTTPStatus.NOT_FOUND))
            return self._send_json(*json_ok(task))
        if path == "/api/users/export":
            users, _ = db.get_users(limit=100000)
            header = [
                "instagram_id",
                "nickname",
                "full_name",
                "followers",
                "following",
                "post_count",
                "category",
                "source_keyword",
                "collected_at",
            ]
            lines = [",".join(header)]
            for item in users:
                row = []
                for key in header:
                    value = str(item.get(key, "") or "").replace('"', '""')
                    row.append(f'"{value}"')
                lines.append(",".join(row))
            data = "\n".join(lines).encode("utf-8-sig")
            self.send_response(HTTPStatus.OK)
            self.send_header("Content-Type", "text/csv; charset=utf-8")
            self.send_header("Content-Disposition", 'attachment; filename="users.csv"')
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)
            return

        return self._send_json(*json_error("찾을 수 없는 경로입니다.", HTTPStatus.NOT_FOUND))

    def do_POST(self):
        parsed = urlparse(self.path)
        path = parsed.path
        body = read_json(self)

        if path == "/api/auth/login":
            username = (body.get("username") or "").strip()
            password = body.get("password") or ""
            user = auth.authenticate(username, password)
            if not user:
                return self._send_json(*json_error("로그인 정보가 올바르지 않습니다.", HTTPStatus.UNAUTHORIZED))
            token, _ = auth.SESSIONS.create(user["id"])
            return self._send_json(*json_ok({"user": auth.safe_user(user)}), cookies=[self._build_session_cookie(token)])

        if path == "/api/auth/logout":
            token = self._get_session_token()
            auth.SESSIONS.delete(token)
            return self._send_json(*json_ok({"logged_out": True}), cookies=[self._build_clear_cookie()])

        user = self._require_auth()
        if not user:
            return

        if path == "/api/auth/change-password":
            current_password = body.get("current_password") or ""
            new_password = body.get("new_password") or ""
            if len(new_password) < 8:
                return self._send_json(*json_error("새 비밀번호는 8자 이상이어야 합니다."))
            full_user = db.get_web_user(user["id"])
            if not auth.verify_password(current_password, full_user["password_hash"]):
                return self._send_json(*json_error("현재 비밀번호가 일치하지 않습니다."))
            db.update_web_user_password(user["id"], auth.hash_password(new_password))
            return self._send_json(*json_ok({"changed": True}))

        if path == "/api/accounts":
            if not self._require_admin(user):
                return
            username = (body.get("username") or "").strip()
            password = body.get("password") or ""
            daily_limit = min(max(int(body.get("daily_limit") or 10), 1), 100)
            proxy_id = body.get("proxy_id") or None
            if not username or not password:
                return self._send_json(*json_error("아이디와 비밀번호를 입력해주세요."))
            try:
                db.add_account(username, password, proxy_id, daily_limit)
            except Exception as exc:
                return self._send_json(*json_error(str(exc)))
            return self._send_json(*json_ok({"created": True}, HTTPStatus.CREATED))

        if path.endswith("/login") and path.startswith("/api/accounts/"):
            if not self._require_admin(user):
                return
            try:
                account_id = int(path.split("/")[-2])
            except ValueError:
                return self._send_json(*json_error("잘못된 계정 ID입니다."))
            account = db.get_account(account_id)
            if not account:
                return self._send_json(*json_error("계정을 찾을 수 없습니다.", HTTPStatus.NOT_FOUND))
            proxy = db.get_proxy(account["proxy_id"]) if account.get("proxy_id") else None
            client = ig.get_client(account_id)
            result = client.login(
                account["username"],
                account["password"],
                proxy=proxy,
                session_data=account.get("session_data"),
            )
            if result["success"]:
                db.update_account_session(account_id, result["session"], "active")
                return self._send_json(*json_ok({"message": "로그인 성공"}))
            db.update_account_session(account_id, None, "inactive")
            return self._send_json(*json_error(result["error"]))

        if path.endswith("/logout") and path.startswith("/api/accounts/"):
            if not self._require_admin(user):
                return
            try:
                account_id = int(path.split("/")[-2])
            except ValueError:
                return self._send_json(*json_error("잘못된 계정 ID입니다."))
            ig.remove_client(account_id)
            db.update_account_session(account_id, None, "inactive")
            return self._send_json(*json_ok({"message": "로그아웃 완료"}))

        if path == "/api/proxies":
            if not self._require_admin(user):
                return
            host = (body.get("host") or "").strip()
            port = int(body.get("port") or 0)
            if not host or not port:
                return self._send_json(*json_error("호스트와 포트를 입력해주세요."))
            db.add_proxy(
                host,
                port,
                body.get("username") or "",
                body.get("password") or "",
                body.get("protocol") or "http",
            )
            return self._send_json(*json_ok({"created": True}, HTTPStatus.CREATED))

        if path == "/api/templates":
            if not self._require_admin(user):
                return
            name = (body.get("name") or "").strip()
            content = (body.get("content") or "").strip()
            template_id = body.get("id")
            if not name or not content:
                return self._send_json(*json_error("템플릿 이름과 내용을 입력해주세요."))
            if template_id:
                db.update_template(int(template_id), name, content)
            else:
                db.add_template(name, content)
            return self._send_json(*json_ok({"saved": True}))

        if path == "/api/admin/users":
            if not self._require_admin(user):
                return
            username = (body.get("username") or "").strip()
            role = body.get("role") or "staff"
            display_name = (body.get("display_name") or "").strip()
            password = body.get("password") or ""
            is_active = 1 if bool_param(body.get("is_active"), True) else 0
            user_id = body.get("id")
            if role not in {"admin", "staff"}:
                return self._send_json(*json_error("권한은 admin 또는 staff여야 합니다."))
            if not username:
                return self._send_json(*json_error("사용자 아이디를 입력해주세요."))

            password_hash = auth.hash_password(password) if password else None
            try:
                if user_id:
                    db.update_web_user(int(user_id), username, role, display_name, is_active, password_hash)
                else:
                    if len(password) < 8:
                        return self._send_json(*json_error("신규 사용자의 비밀번호는 8자 이상이어야 합니다."))
                    db.add_web_user(username, password_hash, role, display_name, is_active)
            except Exception as exc:
                return self._send_json(*json_error(str(exc)))
            return self._send_json(*json_ok({"saved": True}))

        if path == "/api/extract/start":
            account_id = int(body.get("account_id") or 0)
            mode = body.get("mode") or "keyword"
            target = (body.get("target") or "").strip()
            count = min(max(int(body.get("count") or 50), 1), 500)
            delay = min(max(float(body.get("delay") or 3.0), 1.0), 30.0)
            if not account_id or not target:
                return self._send_json(*json_error("계정과 추출 대상을 입력해주세요."))
            task_id = start_task(
                "extract",
                {"target": target, "mode": mode},
                user["id"],
                perform_extract,
                (account_id, mode, target, count, delay),
            )
            return self._send_json(*json_ok({"task_id": task_id}, HTTPStatus.ACCEPTED))

        if path == "/api/dm/start":
            account_id = int(body.get("account_id") or 0)
            template_id = int(body.get("template_id") or 0)
            search = (body.get("search") or "").strip()
            skip_sent = bool_param(body.get("skip_sent"), True)
            limit = min(max(int(body.get("limit") or 5), 1), 20)
            delay_min = min(max(float(body.get("delay_min") or 90), 10.0), 600.0)
            delay_max = min(max(float(body.get("delay_max") or 180), delay_min), 900.0)
            if not account_id or not template_id:
                return self._send_json(*json_error("발송 계정과 템플릿을 선택해주세요."))
            task_id = start_task(
                "dm",
                {"account_id": account_id, "template_id": template_id},
                user["id"],
                perform_dm,
                (account_id, template_id, search, skip_sent, limit, delay_min, delay_max),
            )
            return self._send_json(*json_ok({"task_id": task_id}, HTTPStatus.ACCEPTED))

        return self._send_json(*json_error("지원하지 않는 요청입니다.", HTTPStatus.NOT_FOUND))

    def do_DELETE(self):
        parsed = urlparse(self.path)
        path = parsed.path
        user = self._require_auth()
        if not user:
            return

        if path.startswith("/api/accounts/"):
            if not self._require_admin(user):
                return
            try:
                account_id = int(path.split("/")[-1])
            except ValueError:
                return self._send_json(*json_error("잘못된 계정 ID입니다."))
            ig.remove_client(account_id)
            db.delete_account(account_id)
            return self._send_json(*json_ok({"deleted": True}))

        if path.startswith("/api/proxies/"):
            if not self._require_admin(user):
                return
            try:
                proxy_id = int(path.split("/")[-1])
            except ValueError:
                return self._send_json(*json_error("잘못된 프록시 ID입니다."))
            db.delete_proxy(proxy_id)
            return self._send_json(*json_ok({"deleted": True}))

        if path.startswith("/api/templates/"):
            if not self._require_admin(user):
                return
            try:
                template_id = int(path.split("/")[-1])
            except ValueError:
                return self._send_json(*json_error("잘못된 템플릿 ID입니다."))
            db.delete_template(template_id)
            return self._send_json(*json_ok({"deleted": True}))

        if path.startswith("/api/admin/users/"):
            if not self._require_admin(user):
                return
            try:
                web_user_id = int(path.split("/")[-1])
            except ValueError:
                return self._send_json(*json_error("잘못된 사용자 ID입니다."))
            if web_user_id == user["id"]:
                return self._send_json(*json_error("현재 로그인한 관리자 계정은 삭제할 수 없습니다."))
            db.delete_web_user(web_user_id)
            return self._send_json(*json_ok({"deleted": True}))

        if path == "/api/users":
            if not self._require_admin(user):
                return
            body = read_json(self)
            ids = [int(item) for item in body.get("ids", [])]
            if not ids:
                return self._send_json(*json_error("삭제할 사용자를 선택해주세요."))
            db.delete_users(ids)
            return self._send_json(*json_ok({"deleted": len(ids)}))

        return self._send_json(*json_error("지원하지 않는 삭제 요청입니다.", HTTPStatus.NOT_FOUND))

    def log_message(self, fmt, *args):
        return

    def _serve_file(self, path: Path, content_type: str):
        if not path.exists() or not path.is_file():
            return self._send_json(*json_error("파일을 찾을 수 없습니다.", HTTPStatus.NOT_FOUND))
        data = path.read_bytes()
        self.send_response(HTTPStatus.OK)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def _send_json(self, status: HTTPStatus, payload: bytes, cookies=None):
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        if cookies:
            for cookie in cookies:
                self.send_header("Set-Cookie", cookie)
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)

    def _get_cookie(self, name: str):
        raw = self.headers.get("Cookie")
        if not raw:
            return None
        cookies = SimpleCookie()
        cookies.load(raw)
        morsel = cookies.get(name)
        return morsel.value if morsel else None

    def _get_session_token(self):
        return self._get_cookie(SESSION_COOKIE)

    def _current_user(self):
        token = self._get_session_token()
        user_id = auth.SESSIONS.get_user_id(token)
        if not user_id:
            return None
        return db.get_web_user(user_id)

    def _require_auth(self):
        user = self._current_user()
        if not user:
            self._send_json(*json_error("로그인이 필요합니다.", HTTPStatus.UNAUTHORIZED))
            return None
        if not user.get("is_active"):
            self._send_json(*json_error("비활성화된 사용자입니다.", HTTPStatus.FORBIDDEN))
            return None
        return user

    def _require_admin(self, user: dict):
        if user.get("role") != "admin":
            self._send_json(*json_error("관리자 권한이 필요합니다.", HTTPStatus.FORBIDDEN))
            return False
        return True

    def _build_session_cookie(self, token: str):
        secure = "; Secure" if bool_param(os.getenv("COOKIE_SECURE"), False) else ""
        return f"{SESSION_COOKIE}={token}; HttpOnly; SameSite=Lax; Path=/{secure}"

    def _build_clear_cookie(self):
        secure = "; Secure" if bool_param(os.getenv("COOKIE_SECURE"), False) else ""
        return f"{SESSION_COOKIE}=; HttpOnly; SameSite=Lax; Path=/; Max-Age=0{secure}"


def run(host: str = "127.0.0.1", port: int = 8080):
    db.init_db()
    default_admin = auth.ensure_default_admin()
    server = ThreadingHTTPServer((host, port), InstaWebHandler)
    print(f"Web app running at http://{host}:{port}")
    if default_admin:
        print(
            "Default admin created:",
            json.dumps(default_admin, ensure_ascii=False),
        )
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--host", default=os.getenv("HOST", "127.0.0.1"))
    parser.add_argument("--port", type=int, default=int(os.getenv("PORT", "8080")))
    args = parser.parse_args()
    run(args.host, args.port)


if __name__ == "__main__":
    main()
