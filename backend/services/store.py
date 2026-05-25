"""SQLite 持久化存储 —— 替代内存字典，服务重启不丢数据。"""

from __future__ import annotations

import json
import sqlite3
import threading
import uuid
from pathlib import Path
from typing import Any

DB_DIR = Path(__file__).resolve().parents[2] / 'data'
DB_PATH = DB_DIR / 'travel.db'

CREATE_SESSIONS = '''
CREATE TABLE IF NOT EXISTS sessions (
    id TEXT PRIMARY KEY,
    review_id TEXT DEFAULT '',
    state_json TEXT DEFAULT '{}',
    created_at TEXT DEFAULT (datetime('now')),
    updated_at TEXT DEFAULT (datetime('now'))
)
'''

CREATE_REVIEWS = '''
CREATE TABLE IF NOT EXISTS reviews (
    id TEXT PRIMARY KEY,
    session_id TEXT DEFAULT '',
    request_json TEXT DEFAULT '{}',
    state_json TEXT DEFAULT '{}',
    created_at TEXT DEFAULT (datetime('now'))
)
'''

CREATE_PLANS = '''
CREATE TABLE IF NOT EXISTS plans (
    id TEXT PRIMARY KEY,
    title TEXT DEFAULT '',
    destination TEXT DEFAULT '',
    days INTEGER DEFAULT 0,
    departure_city TEXT DEFAULT '',
    depart_date TEXT DEFAULT '',
    plan_json TEXT DEFAULT '{}',
    created_at TEXT DEFAULT (datetime('now'))
)
'''


class Store:
    """线程安全的 SQLite 持久化存储。"""

    def __init__(self) -> None:
        DB_DIR.mkdir(parents=True, exist_ok=True)
        self._local = threading.local()
        self._init_db()

    def _get_conn(self) -> sqlite3.Connection:
        if not hasattr(self._local, 'conn') or self._local.conn is None:
            self._local.conn = sqlite3.connect(str(DB_PATH))
            self._local.conn.row_factory = sqlite3.Row
        return self._local.conn

    def _init_db(self) -> None:
        conn = sqlite3.connect(str(DB_PATH))
        conn.execute(CREATE_SESSIONS)
        conn.execute(CREATE_REVIEWS)
        conn.execute(CREATE_PLANS)
        conn.commit()
        conn.close()

    # ── 会话 ──────────────────────────────────────────────

    def save_session(self, session_id: str, state: dict[str, Any], review_id: str = '') -> None:
        conn = self._get_conn()
        conn.execute(
            'INSERT OR REPLACE INTO sessions (id, review_id, state_json, updated_at) VALUES (?, ?, ?, datetime(\'now\'))',
            (session_id, review_id, json.dumps(state, ensure_ascii=False, default=str)),
        )
        conn.commit()

    def get_session(self, session_id: str) -> dict[str, Any] | None:
        conn = self._get_conn()
        row = conn.execute('SELECT state_json FROM sessions WHERE id = ?', (session_id,)).fetchone()
        if row:
            return json.loads(row['state_json'])
        return None

    def delete_session(self, session_id: str) -> None:
        conn = self._get_conn()
        conn.execute('DELETE FROM sessions WHERE id = ?', (session_id,))
        conn.commit()

    # ── 审核 ──────────────────────────────────────────────

    def save_review(self, review_id: str, session_id: str, request: dict[str, Any], state: dict[str, Any]) -> None:
        conn = self._get_conn()
        conn.execute(
            'INSERT OR REPLACE INTO reviews (id, session_id, request_json, state_json) VALUES (?, ?, ?, ?)',
            (review_id, session_id, json.dumps(request, ensure_ascii=False, default=str), json.dumps(state, ensure_ascii=False, default=str)),
        )
        conn.commit()

    def get_review(self, review_id: str) -> dict[str, Any] | None:
        conn = self._get_conn()
        row = conn.execute('SELECT * FROM reviews WHERE id = ?', (review_id,)).fetchone()
        if row:
            return {
                'session_id': row['session_id'],
                'request': json.loads(row['request_json']),
                'state': json.loads(row['state_json']),
            }
        return None

    def delete_review(self, review_id: str) -> None:
        conn = self._get_conn()
        conn.execute('DELETE FROM reviews WHERE id = ?', (review_id,))
        conn.commit()

    # ── 历史方案 ──────────────────────────────────────────

    def save_plan(self, plan: dict[str, Any]) -> str:
        """保存最终方案，返回 plan_id。"""
        plan_id = uuid.uuid4().hex[:12]
        conn = self._get_conn()
        conn.execute(
            'INSERT INTO plans (id, title, destination, days, departure_city, depart_date, plan_json) VALUES (?, ?, ?, ?, ?, ?, ?)',
            (
                plan_id,
                plan.get('title', ''),
                plan.get('destination', ''),
                plan.get('days', 0),
                plan.get('departure_city', ''),
                plan.get('start_date', ''),
                json.dumps(plan, ensure_ascii=False, default=str),
            ),
        )
        conn.commit()
        return plan_id

    def list_plans(self) -> list[dict[str, Any]]:
        """返回所有方案摘要列表（不含完整 plan_json）。"""
        conn = self._get_conn()
        rows = conn.execute(
            'SELECT id, title, destination, days, departure_city, depart_date, created_at FROM plans ORDER BY created_at DESC'
        ).fetchall()
        return [dict(row) for row in rows]

    def get_plan(self, plan_id: str) -> dict[str, Any] | None:
        """获取单个方案的完整数据。"""
        conn = self._get_conn()
        row = conn.execute('SELECT * FROM plans WHERE id = ?', (plan_id,)).fetchone()
        if row:
            d = dict(row)
            d['plan'] = json.loads(d.pop('plan_json', '{}'))
            return d
        return None

    def delete_plan(self, plan_id: str) -> bool:
        """删除方案，返回是否成功。"""
        conn = self._get_conn()
        cursor = conn.execute('DELETE FROM plans WHERE id = ?', (plan_id,))
        conn.commit()
        return cursor.rowcount > 0


store = Store()
