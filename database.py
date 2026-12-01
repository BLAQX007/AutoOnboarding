import sqlite3
from datetime import datetime, timezone

DB_PATH = "autoonboard.db"


def get_conn():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    with get_conn() as conn:
        conn.executescript("""
            CREATE TABLE IF NOT EXISTS employees (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                username TEXT UNIQUE NOT NULL,
                full_name TEXT NOT NULL,
                email TEXT UNIQUE NOT NULL,
                department TEXT NOT NULL,
                ou_path TEXT NOT NULL,
                ad_groups TEXT NOT NULL,
                licenses TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'Active',
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS audit_log (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                timestamp TEXT NOT NULL,
                action TEXT NOT NULL,
                username TEXT NOT NULL,
                details TEXT NOT NULL
            );
        """)


def log_audit(conn, action: str, username: str, details: str):
    now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")
    conn.execute(
        "INSERT INTO audit_log (timestamp, action, username, details) VALUES (?, ?, ?, ?)",
        (now, action, username, details),
    )
