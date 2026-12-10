"""骰子服务端：服务端掷骰、SQLite 记录历史与每分钟统计、托管静态页面。零第三方依赖。"""

import json
import os
import secrets
import sqlite3
import threading
from datetime import datetime, timedelta, timezone
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.environ.get("DICE_DB", os.path.join(BASE_DIR, "rolls.db"))
# 统计间隔（秒），默认 60 秒；验证时可用环境变量临时缩短
STATS_INTERVAL = int(os.environ.get("DICE_STATS_INTERVAL", "60"))

_stats_stop = threading.Event()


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
        # 每分钟统计：stat_at 为统计窗口的结束时刻（UTC，整分钟），作为唯一键防重复
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS minute_stats (
                stat_at TEXT PRIMARY KEY,
                roll_count INTEGER NOT NULL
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


def run_stats_once():
    """统计刚刚过去的一个完整分钟内的掷骰次数，写入统计表。"""
    now = datetime.now(timezone.utc)
    end = now.replace(second=0, microsecond=0)   # 当前分钟的起点 = 上一分钟的结束
    start = end - timedelta(minutes=1)
    start_s = start.isoformat(timespec="seconds")
    end_s = end.isoformat(timespec="seconds")

    conn = sqlite3.connect(DB_PATH)
    try:
        conn.execute("PRAGMA busy_timeout=5000")
        with conn:
            count = conn.execute(
                "SELECT COUNT(*) FROM rolls WHERE created_at >= ? AND created_at < ?",
                (start_s, end_s),
            ).fetchone()[0]
            conn.execute(
                "INSERT OR REPLACE INTO minute_stats (stat_at, roll_count) VALUES (?, ?)",
                (end_s, count),
            )
    finally:
        conn.close()


def stats_worker():
    """程序内定时循环：启动时先补一次，之后每 STATS_INTERVAL 秒统计一次。"""
    # 启动即统计上一分钟，避免页面刚打开时统计区空白
    try:
        run_stats_once()
    except Exception as exc:
        print(f"stats error: {exc}", flush=True)

    while not _stats_stop.wait(STATS_INTERVAL):
        try:
            run_stats_once()
        except Exception as exc:  # 不让统计线程因偶发错误退出
            print(f"stats error: {exc}", flush=True)


def read_stats(limit=10):
    conn = sqlite3.connect(DB_PATH)
    try:
        conn.execute("PRAGMA busy_timeout=5000")
        rows = conn.execute(
            "SELECT stat_at, roll_count FROM minute_stats ORDER BY stat_at DESC LIMIT ?",
            (limit,),
        ).fetchall()
    finally:
        conn.close()
    return [{"stat_at": row[0], "roll_count": row[1]} for row in rows]


class DiceHandler(SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=BASE_DIR, **kwargs)

    def _send_json(self, payload):
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        path = urlparse(self.path).path

        if path == "/api/roll":
            # 掷骰逻辑只在服务端执行；secrets 提供密码学安全随机
            value = secrets.randbelow(6) + 1
            save_roll(value)
            self._send_json({"value": value})
            return

        if path == "/api/history":
            self._send_json({"items": read_history(10)})
            return

        if path == "/api/stats":
            self._send_json({"items": read_stats(10)})
            return

        if path == "/api/health":
            self._send_json({"ok": True})
            return

        super().do_GET()

    def end_headers(self):
        # 页面和脚本不缓存，避免用户浏览器里残留旧版前端
        self.send_header("Cache-Control", "no-store")
        super().end_headers()


if __name__ == "__main__":
    init_db()
    threading.Thread(target=stats_worker, name="stats-worker", daemon=True).start()
    port = int(os.environ.get("PORT", "3000"))
    server = ThreadingHTTPServer(("0.0.0.0", port), DiceHandler)
    print(
        f"Serving on 0.0.0.0:{port}, DB: {DB_PATH}, stats interval: {STATS_INTERVAL}s",
        flush=True,
    )
    server.serve_forever()
