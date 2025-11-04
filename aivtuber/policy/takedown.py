from __future__ import annotations

import csv
import datetime as dt
import json
import pathlib
import shutil
import sqlite3
import time
from dataclasses import dataclass
from typing import Iterable, List, Optional, Sequence

from aivtuber.utils.logging import get_logger

log = get_logger()

TAKEDOWN_DB = "data/policy/takedown.sqlite"


@dataclass
class TakedownRequest:
    request_id: int
    source_url: str
    reason: str
    doc_ids: Sequence[str]
    created_at: float


def _ensure_db(db_path: str = TAKEDOWN_DB) -> None:
    path = pathlib.Path(db_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with sqlite3.connect(path) as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS requests (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                source_url TEXT NOT NULL,
                reason TEXT NOT NULL,
                doc_ids TEXT NOT NULL,
                created_at REAL NOT NULL
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS applied (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                request_id INTEGER NOT NULL,
                mode TEXT NOT NULL,
                stage TEXT NOT NULL,
                file_path TEXT NOT NULL,
                action TEXT NOT NULL,
                ts REAL NOT NULL
            )
            """
        )
        conn.commit()


def register_takedown(
    source_url: str,
    reason: str,
    doc_ids: Sequence[str],
    db_path: str = TAKEDOWN_DB,
) -> int:
    _ensure_db(db_path)
    doc_ids = [str(doc_id) for doc_id in doc_ids]
    with sqlite3.connect(db_path) as conn:
        conn.execute(
            "INSERT INTO requests(source_url, reason, doc_ids, created_at) VALUES(?, ?, ?, ?)",
            (source_url, reason, json.dumps(doc_ids, ensure_ascii=False), time.time()),
        )
        request_id = int(conn.execute("SELECT last_insert_rowid()").fetchone()[0])
        conn.commit()
    log.info("takedown.registered", request_id=request_id, doc_count=len(doc_ids))
    return request_id


def _iter_jsonl_records(path: pathlib.Path) -> Iterable[dict]:
    with path.open("r", encoding="utf-8") as handle:
        for line in handle:
            line = line.strip()
            if not line:
                continue
            try:
                yield json.loads(line)
            except json.JSONDecodeError:
                continue


def _write_jsonl(path: pathlib.Path, records: Iterable[dict]) -> None:
    with path.open("w", encoding="utf-8") as handle:
        for record in records:
            handle.write(json.dumps(record, ensure_ascii=False) + "\n")


def _apply_to_file(file_path: pathlib.Path, doc_ids: set[str], mode: str) -> str:
    if not file_path.exists() or file_path.suffix.lower() != ".jsonl":
        return "skip"

    backup = file_path.with_suffix(file_path.suffix + ".bak")
    if not backup.exists():
        shutil.copyfile(file_path, backup)

    records = list(_iter_jsonl_records(file_path))
    if not records:
        return "skip"

    changed = False
    output = []
    for record in records:
        record_id = str(record.get("doc_id"))
        if record_id not in doc_ids:
            output.append(record)
            continue

        changed = True
        if mode == "soft":
            record = {**record, "text": "<removed: takedown>", "user_hash": None}
            record.setdefault("meta", {})["takedown"] = True
            output.append(record)
        else:
            # hard delete simply drops the record
            continue

    if not changed:
        return "skip"

    if mode == "hard" and not output:
        file_path.unlink(missing_ok=True)
        return "delete"

    _write_jsonl(file_path, output)
    return "mask" if mode == "soft" else "delete"


def apply_takedowns(
    request_id: int,
    mode: str,
    stages: Sequence[str],
    db_path: str = TAKEDOWN_DB,
) -> int:
    if mode not in {"soft", "hard"}:
        raise ValueError("mode must be 'soft' or 'hard'")

    _ensure_db(db_path)
    with sqlite3.connect(db_path) as conn:
        row = conn.execute(
            "SELECT doc_ids FROM requests WHERE id=?",
            (request_id,),
        ).fetchone()
        if not row:
            raise ValueError(f"request not found: {request_id}")
        doc_ids = set(json.loads(row[0]))

    total_actions = 0
    for stage in stages:
        stage_dir = pathlib.Path(f"data/{stage}")
        if not stage_dir.exists():
            continue
        for file_path in stage_dir.rglob("*.jsonl"):
            action = _apply_to_file(file_path, doc_ids, mode)
            if action == "skip":
                continue
            total_actions += 1
            with sqlite3.connect(db_path) as conn:
                conn.execute(
                    "INSERT INTO applied(request_id, mode, stage, file_path, action, ts) VALUES(?, ?, ?, ?, ?, ?)",
                    (request_id, mode, stage, str(file_path), action, time.time()),
                )
                conn.commit()

    log.info(
        "takedown.applied",
        request_id=request_id,
        mode=mode,
        actions=total_actions,
        stages="|".join(stages),
    )
    return total_actions


def audit_events(
    since_ts: Optional[float] = None,
    db_path: str = TAKEDOWN_DB,
) -> list[tuple[int, str, str, str, str, float]]:
    _ensure_db(db_path)
    query = "SELECT request_id, mode, stage, file_path, action, ts FROM applied"
    args: list[float] = []
    if since_ts is not None:
        query += " WHERE ts >= ?"
        args.append(float(since_ts))

    with sqlite3.connect(db_path) as conn:
        rows = conn.execute(query, args).fetchall()
    return [(int(r[0]), r[1], r[2], r[3], r[4], float(r[5])) for r in rows]


def write_audit_report(
    rows: Iterable[tuple[int, str, str, str, str, float]],
    out_csv: str,
    out_html: str,
) -> None:
    headers = ["request_id", "mode", "stage", "file_path", "action", "ts_iso"]
    pathlib.Path(out_csv).parent.mkdir(parents=True, exist_ok=True)
    pathlib.Path(out_html).parent.mkdir(parents=True, exist_ok=True)

    with open(out_csv, "w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(headers)
        for request_id, mode, stage, file_path, action, ts in rows:
            ts_iso = dt.datetime.utcfromtimestamp(ts).isoformat() + "Z"
            writer.writerow([request_id, mode, stage, file_path, action, ts_iso])

    cells = []
    for request_id, mode, stage, file_path, action, ts in rows:
        ts_iso = dt.datetime.utcfromtimestamp(ts).isoformat() + "Z"
        cells.append(
            f"<tr><td>{request_id}</td><td>{mode}</td><td>{stage}</td>"
            f"<td>{file_path}</td><td>{action}</td><td>{ts_iso}</td></tr>"
        )

    html_doc = (
        "<!DOCTYPE html><html><head><meta charset='utf-8'><title>Takedown Audit</title>"
        "<style>table{border-collapse:collapse}td,th{border:1px solid #ddd;padding:6px}"
        "th{background:#f4f4f4}</style></head><body>"
        "<h3>Takedown Audit</h3><table><thead><tr>"
        + "".join(f"<th>{h}</th>" for h in headers)
        + "</tr></thead><tbody>"
        + "".join(cells)
        + "</tbody></table></body></html>"
    )
    pathlib.Path(out_html).write_text(html_doc, encoding="utf-8")


class TakedownStore:
    def __init__(self, db_path: str = TAKEDOWN_DB) -> None:
        self.db_path = db_path
        _ensure_db(db_path)

    def register(self, source_url: str, reason: str, doc_ids: Sequence[str]) -> int:
        return register_takedown(source_url, reason, doc_ids, self.db_path)

    def apply(self, request_id: int, mode: str, stages: Sequence[str]) -> int:
        return apply_takedowns(request_id, mode, stages, self.db_path)

    def audit(self, since_ts: Optional[float] = None) -> list[tuple[int, str, str, str, str, float]]:
        return audit_events(since_ts, self.db_path)

    def write_report(self, out_csv: str, out_html: str) -> None:
        rows = self.audit()
        write_audit_report(rows, out_csv, out_html)
