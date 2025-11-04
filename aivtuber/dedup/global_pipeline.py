from __future__ import annotations

import json
import pathlib
from typing import Any, Dict

from aivtuber.dedup.global_index import DEFAULT_DB, GlobalIndex


def _iter_jsonl(path: pathlib.Path):
    with path.open("r", encoding="utf-8") as handle:
        for line in handle:
            line = line.strip()
            if not line:
                continue
            try:
                yield json.loads(line)
            except json.JSONDecodeError:
                continue


def _write_jsonl(path: pathlib.Path, records: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as handle:
        for record in records:
            handle.write(json.dumps(record, ensure_ascii=False) + "\n")


def dedup_global(
    in_dir: str,
    out_dir: str,
    index_db: str = DEFAULT_DB,
    jaccard_thr: float = 0.9,
    simhash_thr: float = 0.85,
) -> Dict[str, Any]:
    """Deduplicate corpus across files using a global MinHash/SimHash index."""
    index = GlobalIndex(db_path=index_db)
    in_root = pathlib.Path(in_dir)
    out_root = pathlib.Path(out_dir)

    kept = dropped = files = 0
    for in_path in in_root.rglob("*.jsonl"):
        rel = in_path.relative_to(in_root)
        out_path = out_root / rel
        records = []
        for obj in _iter_jsonl(in_path):
            text = obj.get("text")
            if not text:
                records.append(obj)
                continue
            if index.is_duplicate(text, jaccard_thr=jaccard_thr, simhash_thr=simhash_thr):
                dropped += 1
                continue
            index.add(text, file=str(in_path), channel=obj.get("channel", ""), ts=obj.get("ts"))
            records.append(obj)
            kept += 1
        files += 1
        _write_jsonl(out_path, records)

    return {
        "files": files,
        "kept": kept,
        "dropped": dropped,
        "index": index_db,
    }
