import sqlite3
import os
from datetime import datetime

DB_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "insta_manager.db")


def get_connection():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    conn = get_connection()
    c = conn.cursor()

    c.execute("""
        CREATE TABLE IF NOT EXISTS accounts (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT NOT NULL UNIQUE,
            password TEXT NOT NULL,
            proxy_id INTEGER,
            daily_limit INTEGER DEFAULT 50,
            session_data TEXT,
            status TEXT DEFAULT 'inactive',
            created_at TEXT DEFAULT CURRENT_TIMESTAMP
        )
    """)

    c.execute("""
        CREATE TABLE IF NOT EXISTS proxies (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            host TEXT NOT NULL,
            port INTEGER NOT NULL,
            username TEXT,
            password TEXT,
            protocol TEXT DEFAULT 'http',
            created_at TEXT DEFAULT CURRENT_TIMESTAMP
        )
    """)

    c.execute("""
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            instagram_id TEXT NOT NULL UNIQUE,
            nickname TEXT,
            full_name TEXT,
            bio TEXT,
            followers INTEGER DEFAULT 0,
            following INTEGER DEFAULT 0,
            post_count INTEGER DEFAULT 0,
            category TEXT,
            is_private INTEGER DEFAULT 0,
            profile_pic_url TEXT,
            reel1_views INTEGER DEFAULT 0,
            reel2_views INTEGER DEFAULT 0,
            reel3_views INTEGER DEFAULT 0,
            reel4_views INTEGER DEFAULT 0,
            reel5_views INTEGER DEFAULT 0,
            source_keyword TEXT,
            collected_at TEXT DEFAULT CURRENT_TIMESTAMP
        )
    """)

    c.execute("""
        CREATE TABLE IF NOT EXISTS dm_templates (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            content TEXT NOT NULL,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP
        )
    """)

    c.execute("""
        CREATE TABLE IF NOT EXISTS dm_history (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER,
            instagram_id TEXT,
            account_id INTEGER,
            template_id INTEGER,
            sent_at TEXT DEFAULT CURRENT_TIMESTAMP,
            status TEXT DEFAULT 'pending',
            error_msg TEXT,
            FOREIGN KEY(user_id) REFERENCES users(id),
            FOREIGN KEY(account_id) REFERENCES accounts(id),
            FOREIGN KEY(template_id) REFERENCES dm_templates(id)
        )
    """)

    c.execute("""
        CREATE TABLE IF NOT EXISTS web_users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT NOT NULL UNIQUE,
            password_hash TEXT NOT NULL,
            role TEXT NOT NULL DEFAULT 'staff',
            display_name TEXT,
            is_active INTEGER DEFAULT 1,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP
        )
    """)

    conn.commit()
    conn.close()


# ─── Accounts ────────────────────────────────────────────────────
def get_all_accounts():
    conn = get_connection()
    rows = conn.execute("SELECT * FROM accounts ORDER BY id").fetchall()
    conn.close()
    return [dict(r) for r in rows]


def get_account(account_id):
    conn = get_connection()
    row = conn.execute("SELECT * FROM accounts WHERE id=?", (account_id,)).fetchone()
    conn.close()
    return dict(row) if row else None


def get_account_by_username(username):
    conn = get_connection()
    row = conn.execute("SELECT * FROM accounts WHERE username=?", (username,)).fetchone()
    conn.close()
    return dict(row) if row else None


def add_account(username, password, proxy_id=None, daily_limit=50):
    conn = get_connection()
    conn.execute(
        "INSERT INTO accounts (username, password, proxy_id, daily_limit) VALUES (?,?,?,?)",
        (username, password, proxy_id, daily_limit)
    )
    conn.commit()
    conn.close()


def delete_account(account_id):
    conn = get_connection()
    conn.execute("DELETE FROM accounts WHERE id=?", (account_id,))
    conn.commit()
    conn.close()


def update_account(account_id, username, password, proxy_id=None, daily_limit=10):
    conn = get_connection()
    conn.execute(
        """
        UPDATE accounts
        SET username=?, password=?, proxy_id=?, daily_limit=?
        WHERE id=?
        """,
        (username, password, proxy_id, daily_limit, account_id),
    )
    conn.commit()
    conn.close()


def update_account_session(account_id, session_data, status):
    conn = get_connection()
    conn.execute(
        "UPDATE accounts SET session_data=?, status=? WHERE id=?",
        (session_data, status, account_id)
    )
    conn.commit()
    conn.close()


# ─── Proxies ──────────────────────────────────────────────────────
def get_all_proxies():
    conn = get_connection()
    rows = conn.execute("SELECT * FROM proxies ORDER BY id").fetchall()
    conn.close()
    return [dict(r) for r in rows]


def get_proxy(proxy_id):
    conn = get_connection()
    row = conn.execute("SELECT * FROM proxies WHERE id=?", (proxy_id,)).fetchone()
    conn.close()
    return dict(row) if row else None


def add_proxy(host, port, username="", password="", protocol="http"):
    conn = get_connection()
    conn.execute(
        "INSERT INTO proxies (host, port, username, password, protocol) VALUES (?,?,?,?,?)",
        (host, port, username, password, protocol)
    )
    conn.commit()
    conn.close()


def delete_proxy(proxy_id):
    conn = get_connection()
    conn.execute("DELETE FROM proxies WHERE id=?", (proxy_id,))
    conn.commit()
    conn.close()


def update_proxy(proxy_id, host, port, username="", password="", protocol="http"):
    conn = get_connection()
    conn.execute(
        """
        UPDATE proxies
        SET host=?, port=?, username=?, password=?, protocol=?
        WHERE id=?
        """,
        (host, port, username, password, protocol, proxy_id),
    )
    conn.commit()
    conn.close()


# ─── Users (collected DB) ────────────────────────────────────────
def insert_user(data: dict):
    conn = get_connection()
    try:
        conn.execute("""
            INSERT OR IGNORE INTO users
            (instagram_id, nickname, full_name, bio, followers, following, post_count,
             category, is_private, profile_pic_url, source_keyword)
            VALUES (:instagram_id, :nickname, :full_name, :bio, :followers, :following,
                    :post_count, :category, :is_private, :profile_pic_url, :source_keyword)
        """, data)
        conn.commit()
    except Exception as e:
        print(f"insert_user error: {e}")
    finally:
        conn.close()


def get_users(search="", not_sent=False, limit=1000, offset=0):
    conn = get_connection()
    where_clauses = []
    params = []
    if search:
        where_clauses.append("(instagram_id LIKE ? OR nickname LIKE ?)")
        params += [f"%{search}%", f"%{search}%"]
    if not_sent:
        where_clauses.append(
            "instagram_id NOT IN (SELECT instagram_id FROM dm_history WHERE status='sent')"
        )
    where = ("WHERE " + " AND ".join(where_clauses)) if where_clauses else ""
    rows = conn.execute(
        f"SELECT * FROM users {where} ORDER BY collected_at DESC LIMIT ? OFFSET ?",
        params + [limit, offset]
    ).fetchall()
    total = conn.execute(
        f"SELECT COUNT(*) FROM users {where}", params
    ).fetchone()[0]
    conn.close()
    return [dict(r) for r in rows], total


def delete_users(ids: list):
    conn = get_connection()
    conn.executemany("DELETE FROM users WHERE id=?", [(i,) for i in ids])
    conn.commit()
    conn.close()


def get_user_count():
    conn = get_connection()
    n = conn.execute("SELECT COUNT(*) FROM users").fetchone()[0]
    conn.close()
    return n


# ─── DM Templates ────────────────────────────────────────────────
def get_templates():
    conn = get_connection()
    rows = conn.execute("SELECT * FROM dm_templates ORDER BY id").fetchall()
    conn.close()
    return [dict(r) for r in rows]


def add_template(name, content):
    conn = get_connection()
    conn.execute("INSERT INTO dm_templates (name, content) VALUES (?,?)", (name, content))
    conn.commit()
    conn.close()


def update_template(template_id, name, content):
    conn = get_connection()
    conn.execute(
        "UPDATE dm_templates SET name=?, content=? WHERE id=?",
        (name, content, template_id)
    )
    conn.commit()
    conn.close()


def delete_template(template_id):
    conn = get_connection()
    conn.execute("DELETE FROM dm_templates WHERE id=?", (template_id,))
    conn.commit()
    conn.close()


def get_template(template_id):
    conn = get_connection()
    row = conn.execute("SELECT * FROM dm_templates WHERE id=?", (template_id,)).fetchone()
    conn.close()
    return dict(row) if row else None


# ─── DM History ──────────────────────────────────────────────────
def log_dm(instagram_id, account_id, template_id, status, error_msg=""):
    conn = get_connection()
    user_row = conn.execute(
        "SELECT id FROM users WHERE instagram_id=?", (instagram_id,)
    ).fetchone()
    user_id = user_row["id"] if user_row else None
    conn.execute("""
        INSERT INTO dm_history (user_id, instagram_id, account_id, template_id, status, error_msg)
        VALUES (?,?,?,?,?,?)
    """, (user_id, instagram_id, account_id, template_id, status, error_msg))
    conn.commit()
    conn.close()


def get_history(limit=500):
    conn = get_connection()
    rows = conn.execute("""
        SELECT h.*, a.username as account_name, t.name as template_name
        FROM dm_history h
        LEFT JOIN accounts a ON h.account_id = a.id
        LEFT JOIN dm_templates t ON h.template_id = t.id
        ORDER BY h.sent_at DESC LIMIT ?
    """, (limit,)).fetchall()
    conn.close()
    return [dict(r) for r in rows]


def get_today_sent_count(account_id):
    conn = get_connection()
    today = datetime.now().strftime("%Y-%m-%d")
    n = conn.execute("""
        SELECT COUNT(*) FROM dm_history
        WHERE account_id=? AND status='sent' AND sent_at LIKE ?
    """, (account_id, today + "%")).fetchone()[0]
    conn.close()
    return n


def is_already_sent(instagram_id):
    conn = get_connection()
    n = conn.execute(
        "SELECT COUNT(*) FROM dm_history WHERE instagram_id=? AND status='sent'",
        (instagram_id,)
    ).fetchone()[0]
    conn.close()
    return n > 0


# ─── Web Users ───────────────────────────────────────────────────
def list_web_users():
    conn = get_connection()
    rows = conn.execute(
        "SELECT * FROM web_users ORDER BY role DESC, username COLLATE NOCASE"
    ).fetchall()
    conn.close()
    return [dict(r) for r in rows]


def get_web_user(user_id):
    conn = get_connection()
    row = conn.execute("SELECT * FROM web_users WHERE id=?", (user_id,)).fetchone()
    conn.close()
    return dict(row) if row else None


def get_web_user_by_username(username):
    conn = get_connection()
    row = conn.execute("SELECT * FROM web_users WHERE username=?", (username,)).fetchone()
    conn.close()
    return dict(row) if row else None


def add_web_user(username, password_hash, role="staff", display_name="", is_active=1):
    conn = get_connection()
    conn.execute(
        """
        INSERT INTO web_users (username, password_hash, role, display_name, is_active)
        VALUES (?,?,?,?,?)
        """,
        (username, password_hash, role, display_name, is_active),
    )
    conn.commit()
    conn.close()


def update_web_user(user_id, username, role, display_name="", is_active=1, password_hash=None):
    conn = get_connection()
    if password_hash:
        conn.execute(
            """
            UPDATE web_users
            SET username=?, role=?, display_name=?, is_active=?, password_hash=?
            WHERE id=?
            """,
            (username, role, display_name, is_active, password_hash, user_id),
        )
    else:
        conn.execute(
            """
            UPDATE web_users
            SET username=?, role=?, display_name=?, is_active=?
            WHERE id=?
            """,
            (username, role, display_name, is_active, user_id),
        )
    conn.commit()
    conn.close()


def update_web_user_password(user_id, password_hash):
    conn = get_connection()
    conn.execute("UPDATE web_users SET password_hash=? WHERE id=?", (password_hash, user_id))
    conn.commit()
    conn.close()


def delete_web_user(user_id):
    conn = get_connection()
    conn.execute("DELETE FROM web_users WHERE id=?", (user_id,))
    conn.commit()
    conn.close()
