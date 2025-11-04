from __future__ import annotations

import json
import pathlib
import sqlite3
import time
from typing import Any

DEFAULT_DB = "data/state.sqlite"


class StateStore:
    """SQLite-backed state & audit store for orchestrator jobs."""

    def __init__(self, db_path: str = DEFAULT_DB) -> None:
        self.db_path = db_path

        if db_path == ":memory:":
            conn = sqlite3.connect(
                "file:state_store?mode=memory&cache=shared",
                uri=True,
                check_same_thread=False,
            )
        elif db_path.startswith("file:"):
            conn = sqlite3.connect(db_path, uri=True, check_same_thread=False)
        else:
            path = pathlib.Path(db_path)
            path.parent.mkdir(parents=True, exist_ok=True)
            conn = sqlite3.connect(str(path), check_same_thread=False)

        try:
            conn.execute("PRAGMA journal_mode=WAL")
        except sqlite3.DatabaseError:
            pass

        self._conn = conn
        self._init()

    def _init(self) -> None:
        cur = self._conn.cursor()
        cur.execute(
            """
            CREATE TABLE IF NOT EXISTS kv (
                job_id TEXT,
                k TEXT,
                v TEXT,
                PRIMARY KEY (job_id, k)
            )
            """
        )
        cur.execute(
            """
            CREATE TABLE IF NOT EXISTS audit (
                ts REAL,
                job_id TEXT,
                event TEXT,
                payload TEXT
            )
            """
        )
        self._conn.commit()

    def save_progress(self, job_id: str, key: str, value: Any) -> None:
        self._conn.execute(
            "INSERT OR REPLACE INTO kv(job_id, k, v) VALUES(?, ?, ?)",
            (job_id, key, json.dumps(value, ensure_ascii=False)),
        )
        self._conn.commit()

    def get_progress(self, job_id: str, key: str, default: Any = None) -> Any:
        cur = self._conn.execute("SELECT v FROM kv WHERE job_id=? AND k=?", (job_id, key))
        row = cur.fetchone()
        if not row:
            return default
        try:
            return json.loads(row[0])
        except Exception:
            return default

    def append_log(self, job_id: str, event: str, payload: Any) -> None:
        self._conn.execute(
            "INSERT INTO audit(ts, job_id, event, payload) VALUES(?, ?, ?, ?)",
            (time.time(), job_id, event, json.dumps(payload, ensure_ascii=False)),
        )
        self._conn.commit()

    def audit_rows(self, job_id: str | None = None) -> list[tuple]:
        query = "SELECT ts, job_id, event, payload FROM audit"
        params: tuple[Any, ...]
        if job_id:
            query += " WHERE job_id=?"
            params = (job_id,)
        else:
            params = tuple()

        cur = self._conn.execute(query, params)
        return cur.fetchall()

    def close(self) -> None:
        try:
            self._conn.close()
        except Exception:
            pass

    def __del__(self) -> None:  # pragma: no cover
        self.close()
