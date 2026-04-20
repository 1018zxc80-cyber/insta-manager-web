import hashlib
import hmac
import os
import secrets
import threading
from datetime import datetime, timedelta

import database as db


DEFAULT_ADMIN_USERNAME = "admin"
DEFAULT_ADMIN_PASSWORD = "ChangeMe123!"
SESSION_TTL_HOURS = 12


class SessionStore:
    def __init__(self):
        self._sessions = {}
        self._lock = threading.Lock()

    def create(self, user_id: int):
        token = secrets.token_urlsafe(32)
        expires_at = datetime.utcnow() + timedelta(hours=SESSION_TTL_HOURS)
        with self._lock:
            self._sessions[token] = {"user_id": user_id, "expires_at": expires_at}
        return token, expires_at

    def get_user_id(self, token: str):
        if not token:
            return None
        with self._lock:
            session = self._sessions.get(token)
            if not session:
                return None
            if session["expires_at"] <= datetime.utcnow():
                self._sessions.pop(token, None)
                return None
            return session["user_id"]

    def delete(self, token: str):
        if not token:
            return
        with self._lock:
            self._sessions.pop(token, None)


SESSIONS = SessionStore()


def hash_password(password: str, salt: str = None) -> str:
    salt = salt or secrets.token_hex(16)
    iterations = 120_000
    digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt.encode("utf-8"), iterations)
    return f"pbkdf2_sha256${iterations}${salt}${digest.hex()}"


def verify_password(password: str, password_hash: str) -> bool:
    try:
        algorithm, iteration_text, salt, expected = password_hash.split("$", 3)
    except ValueError:
        return False
    if algorithm != "pbkdf2_sha256":
        return False
    digest = hashlib.pbkdf2_hmac(
        "sha256",
        password.encode("utf-8"),
        salt.encode("utf-8"),
        int(iteration_text),
    ).hex()
    return hmac.compare_digest(digest, expected)


def ensure_default_admin():
    users = db.list_web_users()
    if users:
        return None
    db.add_web_user(
        DEFAULT_ADMIN_USERNAME,
        hash_password(DEFAULT_ADMIN_PASSWORD),
        role="admin",
        display_name="System Admin",
        is_active=1,
    )
    return {"username": DEFAULT_ADMIN_USERNAME, "password": DEFAULT_ADMIN_PASSWORD}


def authenticate(username: str, password: str):
    user = db.get_web_user_by_username(username)
    if not user or not user.get("is_active"):
        return None
    if not verify_password(password, user["password_hash"]):
        return None
    return user


def safe_user(user: dict):
    if not user:
        return None
    return {
        "id": user["id"],
        "username": user["username"],
        "role": user["role"],
        "display_name": user.get("display_name") or user["username"],
        "is_active": bool(user.get("is_active")),
    }
