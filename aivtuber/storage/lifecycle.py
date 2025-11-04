from __future__ import annotations

import hashlib
import json
import os
import pathlib
import sqlite3
import tarfile
import time
from dataclasses import dataclass
from typing import Iterable, List

from aivtuber.utils.logging import get_logger

log = get_logger()

HASH_DB = "data/storage/hash.sqlite"


def _ensure_hashdb(path: str = HASH_DB) -> None:
    db_path = pathlib.Path(path)
    db_path.parent.mkdir(parents=True, exist_ok=True)
    with sqlite3.connect(db_path) as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS file_hash (
                path TEXT PRIMARY KEY,
                size INTEGER NOT NULL,
                mtime REAL NOT NULL,
                sha256 TEXT NOT NULL,
                stage TEXT NOT NULL,
                indexed_at REAL NOT NULL
            )
            """
        )
        conn.commit()


def _iter_stage_files(stage_dir: pathlib.Path) -> Iterable[pathlib.Path]:
    yield from stage_dir.rglob("*.jsonl")


def _sha256_file(path: pathlib.Path, buf_size: int = 65536) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        while chunk := handle.read(buf_size):
            digest.update(chunk)
    return digest.hexdigest()


def _zstd_available() -> bool:
    try:
        import zstandard  # noqa: F401

        return True
    except Exception:
        return False


@dataclass
class StorageLifecycle:
    base_dir: str = "data"
    hash_db: str = HASH_DB
    archive_dir: str = "archives"

    def stage_path(self, stage: str) -> pathlib.Path:
        return pathlib.Path(self.base_dir) / stage

    def ensure_hash_index(self, stage: str) -> int:
        _ensure_hashdb(self.hash_db)
        stage_dir = self.stage_path(stage)
        if not stage_dir.exists():
            return 0

        now = time.time()
        count = 0
        with sqlite3.connect(self.hash_db) as conn:
            for file_path in _iter_stage_files(stage_dir):
                try:
                    stats = file_path.stat()
                    sha = _sha256_file(file_path)
                    conn.execute(
                        """
                        INSERT INTO file_hash(path, size, mtime, sha256, stage, indexed_at)
                        VALUES(?, ?, ?, ?, ?, ?)
                        ON CONFLICT(path) DO UPDATE SET
                            size=excluded.size,
                            mtime=excluded.mtime,
                            sha256=excluded.sha256,
                            stage=excluded.stage,
                            indexed_at=excluded.indexed_at
                        """,
                        (str(file_path), stats.st_size, stats.st_mtime, sha, stage, now),
                    )
                    count += 1
                except Exception as exc:  # pragma: no cover - log surface
                    log.error("storage.hash_index_error", file=str(file_path), error=str(exc))
            conn.commit()
        log.info("storage.hash_index_done", stage=stage, files=count)
        return count

    def gc(self, stage: str, older_than_days: int = 180, apply: bool = False) -> List[str]:
        stage_dir = self.stage_path(stage)
        if not stage_dir.exists():
            return []

        cutoff = time.time() - older_than_days * 86400
        candidates: List[str] = []
        for file_path in _iter_stage_files(stage_dir):
            try:
                if file_path.stat().st_mtime < cutoff:
                    candidates.append(str(file_path))
            except FileNotFoundError:
                continue

        log.info("storage.gc_candidates", stage=stage, count=len(candidates))
        if not apply:
            return candidates

        for file_name in candidates:
            try:
                os.remove(file_name)
            except Exception as exc:
                log.error("storage.gc_delete_error", file=file_name, error=str(exc))
        return candidates

    def _create_manifest(self, stage: str) -> dict:
        self.ensure_hash_index(stage)
        with sqlite3.connect(self.hash_db) as conn:
            rows = conn.execute(
                "SELECT path, sha256, size, mtime FROM file_hash WHERE stage=?",
                (stage,),
            ).fetchall()
        files = [
            {"path": path, "sha256": sha, "size": size, "mtime": mtime}
            for path, sha, size, mtime in rows
        ]
        return {
            "stage": stage,
            "count": len(files),
            "files": files,
            "generated_at": time.time(),
        }

    def archive(self, stage: str) -> str:
        stage_dir = self.stage_path(stage)
        if not stage_dir.exists():
            raise FileNotFoundError(f"stage not found: {stage_dir}")

        archive_root = pathlib.Path(self.archive_dir)
        archive_root.mkdir(parents=True, exist_ok=True)
        timestamp = time.strftime("%Y%m%d-%H%M%S", time.gmtime())

        manifest = self._create_manifest(stage)
        manifest_path = archive_root / f"{stage}-{timestamp}.manifest.json"
        manifest_path.write_text(
            json.dumps(manifest, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )

        if _zstd_available():
            import zstandard as zstd

            archive_path = archive_root / f"{stage}-{timestamp}.tar.zst"
            compressor = zstd.ZstdCompressor(level=10)
            with archive_path.open("wb") as f_out:
                with compressor.stream_writer(f_out) as zstd_writer:
                    with tarfile.open(mode="w|", fileobj=zstd_writer) as tar:
                        tar.add(stage_dir, arcname=stage)
        else:
            archive_path = archive_root / f"{stage}-{timestamp}.tar.gz"
            with tarfile.open(archive_path, mode="w:gz") as tar:
                tar.add(stage_dir, arcname=stage)

        log.info("storage.archive_created", stage=stage, archive=str(archive_path))
        return str(archive_path)

    def verify(self, manifest_path: str) -> dict:
        manifest = json.loads(pathlib.Path(manifest_path).read_text(encoding="utf-8"))
        expected = {
            entry["path"]: (entry["sha256"], entry["size"])
            for entry in manifest.get("files", [])
        }

        ok: list[str] = []
        missing: list[str] = []
        changed: list[str] = []

        for file_path, (sha, size) in expected.items():
            path_obj = pathlib.Path(file_path)
            if not path_obj.exists():
                missing.append(file_path)
                continue
            try:
                current_hash = _sha256_file(path_obj)
                current_size = path_obj.stat().st_size
            except Exception:
                changed.append(file_path)
                continue

            if current_hash == sha and current_size == size:
                ok.append(file_path)
            else:
                changed.append(file_path)

        return {"ok": ok, "missing": missing, "changed": changed}


def scan_stage(stage: str, base_dir: str = "data", hash_db: str = HASH_DB) -> int:
    lifecycle = StorageLifecycle(base_dir=base_dir, hash_db=hash_db)
    return lifecycle.ensure_hash_index(stage)


def gc_stage(
    stage: str,
    older_than_days: int = 180,
    apply: bool = False,
    base_dir: str = "data",
) -> List[str]:
    lifecycle = StorageLifecycle(base_dir=base_dir)
    return lifecycle.gc(stage, older_than_days=older_than_days, apply=apply)


def archive_stage(stage: str, base_dir: str = "data", archive_dir: str = "archives") -> str:
    lifecycle = StorageLifecycle(base_dir=base_dir, archive_dir=archive_dir)
    return lifecycle.archive(stage)


def verify_archive(manifest_path: str) -> dict:
    lifecycle = StorageLifecycle()
    return lifecycle.verify(manifest_path)
