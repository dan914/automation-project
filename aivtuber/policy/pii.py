from __future__ import annotations

import pathlib
import secrets
import sqlite3
import time
from typing import Optional

import yaml

from aivtuber.utils.hashing import user_hash
from aivtuber.utils.logging import get_logger

log = get_logger()

SALT_PATH = "data/policy/pii.sqlite"
CFG_PATH = "config/config.yaml"


def _ensure_db(db_path: str = SALT_PATH) -> None:
    path = pathlib.Path(db_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with sqlite3.connect(path) as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS salt_history (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                salt TEXT NOT NULL,
                changed_at REAL NOT NULL
            )
            """
        )
        conn.commit()


def _read_cfg(path: str = CFG_PATH) -> dict:
    cfg_path = pathlib.Path(path)
    return yaml.safe_load(cfg_path.read_text(encoding="utf-8"))


def _write_cfg(cfg: dict, path: str = CFG_PATH) -> None:
    cfg_path = pathlib.Path(path)
    cfg_path.write_text(
        yaml.safe_dump(cfg, allow_unicode=True, sort_keys=False),
        encoding="utf-8",
    )


def get_salt(cfg_path: str = CFG_PATH, db_path: str = SALT_PATH) -> str:
    _ensure_db(db_path)
    cfg = _read_cfg(cfg_path)
    security = cfg.setdefault("security", {})
    salt = security.get("username_salt")
    if not salt:
        salt = secrets.token_hex(16)
        security["username_salt"] = salt
        _write_cfg(cfg, cfg_path)
        with sqlite3.connect(db_path) as conn:
            conn.execute(
                "INSERT INTO salt_history(salt, changed_at) VALUES(?, ?)",
                (salt, time.time()),
            )
            conn.commit()
    return salt


def set_salt(
    new_salt: str,
    db_path: str = SALT_PATH,
    cfg_path: str = CFG_PATH,
) -> None:
    if len(new_salt) < 16:
        raise ValueError("Salt length must be >= 16 characters")

    _ensure_db(db_path)
    cfg = _read_cfg(cfg_path)
    cfg.setdefault("security", {})["username_salt"] = new_salt
    _write_cfg(cfg, cfg_path)

    with sqlite3.connect(db_path) as conn:
        conn.execute(
            "INSERT INTO salt_history(salt, changed_at) VALUES(?, ?)",
            (new_salt, time.time()),
        )
        conn.commit()

    log.info("pii.salt_set", salt_len=len(new_salt))


def rotate_salt(db_path: str = SALT_PATH, cfg_path: str = CFG_PATH) -> str:
    new_salt = secrets.token_hex(24)
    set_salt(new_salt, db_path=db_path, cfg_path=cfg_path)
    log.info("pii.salt_rotated")
    return new_salt


def salt_status(db_path: str = SALT_PATH, cfg_path: str = CFG_PATH) -> dict:
    _ensure_db(db_path)
    salt = get_salt(cfg_path, db_path)
    masked = f"{salt[:6]}...{salt[-4:]}" if len(salt) >= 12 else "***"

    with sqlite3.connect(db_path) as conn:
        row = conn.execute(
            "SELECT salt, changed_at FROM salt_history ORDER BY id DESC LIMIT 1"
        ).fetchone()

    return {
        "salt_masked": masked,
        "last_changed": float(row[1]) if row else None,
    }


def hash_username(username: str, cfg_path: str = CFG_PATH, db_path: str = SALT_PATH) -> str:
    salt = get_salt(cfg_path, db_path)
    return user_hash(username, salt)
