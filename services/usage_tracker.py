import sqlite3
import os
from datetime import date

DB_PATH = os.path.join(os.path.dirname(__file__), "..", "data", "app.db")

FREE_LIMIT = 3
FREE_MAX_PAGES = 20


def _get_db():
    os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.execute(
        "CREATE TABLE IF NOT EXISTS usage ("
        "  id INTEGER PRIMARY KEY AUTOINCREMENT,"
        "  ip TEXT NOT NULL,"
        "  used_date TEXT NOT NULL,"
        "  filename TEXT,"
        "  summary_type TEXT,"
        "  pages INTEGER DEFAULT 0"
        ")"
    )
    conn.commit()
    return conn


def get_usage_today(ip):
    conn = _get_db()
    row = conn.execute(
        "SELECT COUNT(*) FROM usage WHERE ip = ? AND used_date = ?",
        (ip, date.today().isoformat()),
    ).fetchone()
    conn.close()
    count = row[0] if row else 0
    return {"used": count, "limit": FREE_LIMIT, "remaining": max(0, FREE_LIMIT - count)}


def record_usage(ip, filename="", summary_type="", pages=0):
    conn = _get_db()
    conn.execute(
        "INSERT INTO usage (ip, used_date, filename, summary_type, pages) VALUES (?, ?, ?, ?, ?)",
        (ip, date.today().isoformat(), filename, summary_type, pages),
    )
    conn.commit()
    conn.close()


def can_summarize(ip):
    usage = get_usage_today(ip)
    return usage["remaining"] > 0
