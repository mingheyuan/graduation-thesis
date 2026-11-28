"""业务数据库（SQLite）：用户、Schema、构建任务、智能体消息、审核记录。"""
from __future__ import annotations

import json
import sqlite3
import threading
from datetime import datetime, timezone
from pathlib import Path

DDL = """
CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    username TEXT NOT NULL UNIQUE,
    password_hash TEXT NOT NULL,
    salt TEXT NOT NULL,
    role TEXT NOT NULL DEFAULT 'user',
    created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS schemas (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL UNIQUE,
    description TEXT NOT NULL DEFAULT '',
    content TEXT NOT NULL,
    builtin INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS tasks (
    id TEXT PRIMARY KEY,
    user_id INTEGER NOT NULL,
    title TEXT NOT NULL,
    schema_id INTEGER,
    schema_name TEXT NOT NULL DEFAULT '',
    options TEXT NOT NULL,
    status TEXT NOT NULL,
    text TEXT NOT NULL,
    stats TEXT NOT NULL DEFAULT '{}',
    error TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL,
    finished_at TEXT
);
CREATE TABLE IF NOT EXISTS task_messages (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    task_id TEXT NOT NULL,
    seq INTEGER NOT NULL,
    sender TEXT NOT NULL,
    receiver TEXT NOT NULL,
    type TEXT NOT NULL,
    summary TEXT NOT NULL,
    payload TEXT NOT NULL,
    chunk_id INTEGER,
    ts REAL NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_task_messages ON task_messages(task_id, seq);
CREATE TABLE IF NOT EXISTS audit_records (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    task_id TEXT NOT NULL,
    head TEXT NOT NULL,
    relation TEXT NOT NULL,
    tail TEXT NOT NULL,
    status TEXT NOT NULL,
    confidence REAL,
    reason TEXT NOT NULL DEFAULT '',
    source TEXT NOT NULL DEFAULT 'extract',
    evidence TEXT NOT NULL DEFAULT '',
    relation_id TEXT,
    decided_by TEXT NOT NULL DEFAULT 'audit_agent',
    decided_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_audit_task ON audit_records(task_id);
CREATE INDEX IF NOT EXISTS idx_audit_relation ON audit_records(relation_id);
"""


def now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


class Database:
    """对 sqlite3 的薄封装：单连接 + 互斥锁，查询全部使用参数绑定。"""

    def __init__(self, path: str | Path):
        self.path = str(path)
        if self.path != ":memory:":
            Path(self.path).parent.mkdir(parents=True, exist_ok=True)
        self._conn = sqlite3.connect(self.path, check_same_thread=False)
        self._conn.row_factory = sqlite3.Row
        self._lock = threading.RLock()
        with self._lock:
            self._conn.executescript(DDL)
            self._conn.commit()

    def close(self) -> None:
        self._conn.close()

    def execute(self, sql: str, params: tuple = ()) -> int:
        with self._lock:
            cur = self._conn.execute(sql, params)
            self._conn.commit()
            return cur.lastrowid

    def query(self, sql: str, params: tuple = ()) -> list[dict]:
        with self._lock:
            return [dict(r) for r in self._conn.execute(sql, params).fetchall()]

    def one(self, sql: str, params: tuple = ()) -> dict | None:
        rows = self.query(sql, params)
        return rows[0] if rows else None

    # ---- 用户 ----
    def create_user(self, username: str, password_hash: str, salt: str, role: str = "user") -> int:
        return self.execute(
            "INSERT INTO users (username, password_hash, salt, role, created_at) VALUES (?, ?, ?, ?, ?)",
            (username, password_hash, salt, role, now()),
        )

    def get_user(self, username: str) -> dict | None:
        return self.one("SELECT * FROM users WHERE username = ?", (username,))

    def get_user_by_id(self, user_id: int) -> dict | None:
        return self.one("SELECT * FROM users WHERE id = ?", (user_id,))

    def list_users(self) -> list[dict]:
        return self.query("SELECT id, username, role, created_at FROM users ORDER BY id")

    # ---- Schema ----
    def list_schemas(self) -> list[dict]:
        return [self._schema_row(r) for r in self.query("SELECT * FROM schemas ORDER BY builtin DESC, id")]

    def get_schema(self, schema_id: int) -> dict | None:
        row = self.one("SELECT * FROM schemas WHERE id = ?", (schema_id,))
        return self._schema_row(row) if row else None

    def get_schema_by_name(self, name: str) -> dict | None:
        row = self.one("SELECT * FROM schemas WHERE name = ?", (name,))
        return self._schema_row(row) if row else None

    def save_schema(self, content: dict, builtin: bool = False, schema_id: int | None = None) -> int:
        blob = json.dumps(content, ensure_ascii=False)
        if schema_id is None:
            return self.execute(
                "INSERT INTO schemas (name, description, content, builtin, created_at, updated_at) VALUES (?, ?, ?, ?, ?, ?)",
                (content["name"], content.get("description", ""), blob, int(builtin), now(), now()),
            )
        self.execute(
            "UPDATE schemas SET name = ?, description = ?, content = ?, updated_at = ? WHERE id = ?",
            (content["name"], content.get("description", ""), blob, now(), schema_id),
        )
        return schema_id

    def delete_schema(self, schema_id: int) -> None:
        self.execute("DELETE FROM schemas WHERE id = ?", (schema_id,))

    @staticmethod
    def _schema_row(row: dict) -> dict:
        return {**row, "content": json.loads(row["content"]), "builtin": bool(row["builtin"])}

    # ---- 任务 ----
    def create_task(self, task_id: str, user_id: int, title: str, schema_id: int, schema_name: str,
                    options: dict, text: str) -> None:
        self.execute(
            "INSERT INTO tasks (id, user_id, title, schema_id, schema_name, options, status, text, created_at) "
            "VALUES (?, ?, ?, ?, ?, ?, 'queued', ?, ?)",
            (task_id, user_id, title, schema_id, schema_name, json.dumps(options, ensure_ascii=False), text, now()),
        )

    def update_task(self, task_id: str, *, status: str | None = None, stats: dict | None = None,
                    error: str | None = None, finished: bool = False) -> None:
        sets, params = [], []
        if status is not None:
            sets.append("status = ?")
            params.append(status)
        if stats is not None:
            sets.append("stats = ?")
            params.append(json.dumps(stats, ensure_ascii=False))
        if error is not None:
            sets.append("error = ?")
            params.append(error)
        if finished:
            sets.append("finished_at = ?")
            params.append(now())
        if sets:
            self.execute(f"UPDATE tasks SET {', '.join(sets)} WHERE id = ?", (*params, task_id))

    def get_task(self, task_id: str) -> dict | None:
        row = self.one(
            "SELECT t.*, u.username FROM tasks t LEFT JOIN users u ON u.id = t.user_id WHERE t.id = ?", (task_id,)
        )
        return self._task_row(row) if row else None

    def list_tasks(self, user_id: int | None = None, limit: int = 20, offset: int = 0) -> tuple[list[dict], int]:
        where, params = ("WHERE t.user_id = ?", (user_id,)) if user_id is not None else ("", ())
        total = self.one(f"SELECT count(*) AS n FROM tasks t {where}", params)["n"]
        rows = self.query(
            "SELECT t.id, t.user_id, u.username, t.title, t.schema_name, t.options, t.status, t.stats, t.error, "
            "t.created_at, t.finished_at, length(t.text) AS text_length "
            f"FROM tasks t LEFT JOIN users u ON u.id = t.user_id {where} ORDER BY t.created_at DESC, t.id LIMIT ? OFFSET ?",
            (*params, limit, offset),
        )
        return [self._task_row(r) for r in rows], total

    def mark_interrupted(self) -> None:
        """服务重启时，把上次未跑完的任务标记为失败。"""
        self.execute("UPDATE tasks SET status = 'failed', error = '服务重启，任务中断', finished_at = ? "
                     "WHERE status IN ('queued', 'running')", (now(),))

    @staticmethod
    def _task_row(row: dict) -> dict:
        return {**row, "options": json.loads(row["options"]), "stats": json.loads(row["stats"])}

    # ---- 智能体消息 ----
    def add_message(self, task_id: str, msg: dict) -> None:
        self.execute(
            "INSERT INTO task_messages (task_id, seq, sender, receiver, type, summary, payload, chunk_id, ts) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (task_id, msg["seq"], msg["sender"], msg["receiver"], msg["type"], msg["summary"],
             json.dumps(msg.get("payload") or {}, ensure_ascii=False), msg.get("chunk_id"), msg["ts"]),
        )

    def list_messages(self, task_id: str, after_seq: int = 0) -> list[dict]:
        rows = self.query(
            "SELECT seq, sender, receiver, type, summary, payload, chunk_id, ts FROM task_messages "
            "WHERE task_id = ? AND seq > ? ORDER BY seq", (task_id, after_seq),
        )
        return [{**r, "payload": json.loads(r["payload"])} for r in rows]

    # ---- 审核记录 ----
    def add_audit_record(self, task_id: str, rec: dict) -> int:
        return self.execute(
            "INSERT INTO audit_records (task_id, head, relation, tail, status, confidence, reason, source, evidence, "
            "relation_id, decided_by, decided_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (task_id, rec["head"], rec["relation"], rec["tail"], rec["status"], rec.get("confidence"),
             rec.get("reason", ""), rec.get("source", "extract"), rec.get("evidence", ""), rec.get("relation_id"),
             rec.get("decided_by", "audit_agent"), now()),
        )

    def list_audit_records(self, task_id: str) -> list[dict]:
        return self.query("SELECT * FROM audit_records WHERE task_id = ? ORDER BY id", (task_id,))

    def decide_audit_record(self, relation_id: str, status: str, username: str) -> None:
        self.execute(
            "UPDATE audit_records SET status = ?, decided_by = ?, decided_at = ? WHERE relation_id = ?",
            (status, username, now(), relation_id),
        )
