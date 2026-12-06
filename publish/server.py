"""骰子服务端：服务端掷骰、SQLite 记录历史、托管静态页面。零第三方依赖。"""

import json
import os
import secrets
import sqlite3
from datetime import datetime, timezone
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.environ.get("DICE_DB", os.path.join(BASE_DIR, "rolls.db"))


def init_db():
    conn = sqlite3.connect(DB_PATH)
    try:
        conn.execute("PRAGMA journal_mode=WAL")
        conn.execute("PRAGMA busy_timeout=5000")
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS rolls (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                value INTEGER NOT NULL CHECK (value BETWEEN 1 AND 6),
                created_at TEXT NOT NULL
            )
            """
        )
        conn.commit()
    finally:
        conn.close()


def save_roll(value):
    now = datetime.now(timezone.utc).isoformat(timespec="seconds")
    conn = sqlite3.connect(DB_PATH)
    try:
        conn.execute("PRAGMA busy_timeout=5000")
        with conn:
            conn.execute(
                "INSERT INTO rolls (value, created_at) VALUES (?, ?)",
                (value, now),
            )
    finally:
        conn.close()


def read_history(limit=10):
    conn = sqlite3.connect(DB_PATH)
    try:
        conn.execute("PRAGMA busy_timeout=5000")
        rows = conn.execute(
            "SELECT value, created_at FROM rolls ORDER BY id DESC LIMIT ?",
            (limit,),
        ).fetchall()
    finally:
        conn.close()
    return [{"value": row[0], "created_at": row[1]} for row in rows]


class DiceHandler(SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=BASE_DIR, **kwargs)

    def do_GET(self):
        path = urlparse(self.path).path

        if path == "/api/roll":
            # 掷骰逻辑只在服务端执行；secrets 提供密码学安全随机
            value = secrets.randbelow(6) + 1
            save_roll(value)
            body = json.dumps({"value": value}).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Cache-Control", "no-store")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return

        if path == "/api/history":
            body = json.dumps({"items": read_history(10)}, ensure_ascii=False).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Cache-Control", "no-store")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return

        if path == "/api/health":
            body = b'{"ok":true}'
            self.send_response(200)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return

        super().do_GET()

    def end_headers(self):
        # 页面和脚本不缓存，避免用户浏览器里残留旧版前端
        self.send_header("Cache-Control", "no-store")
        super().end_headers()


if __name__ == "__main__":
    init_db()
    port = int(os.environ.get("PORT", "3000"))
    server = ThreadingHTTPServer(("0.0.0.0", port), DiceHandler)
    print(f"Serving on 0.0.0.0:{port}, DB: {DB_PATH}", flush=True)
    server.serve_forever()
