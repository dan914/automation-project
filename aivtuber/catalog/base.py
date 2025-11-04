from __future__ import annotations

import json
import pathlib
from dataclasses import dataclass
from typing import Iterable, List, Optional, Protocol, Sequence

from aivtuber.orch.state import StateStore


@dataclass
class CatalogItem:
    platform: str
    channel: str
    doc_id: str
    url: str
    published_at: Optional[str] = None
    duration_sec: Optional[int] = None


class CatalogBackend(Protocol):
    def list_items(self, since: Optional[str] = None) -> Iterable[CatalogItem]:
        ...

    def commit(self, state: StateStore, items: Sequence[CatalogItem]) -> None:
        ...


def append_unique_jsonl(path: str, items: Sequence[CatalogItem]) -> int:
    """Append items to JSONL, deduping by (platform, channel, doc_id)."""
    jsonl_path = pathlib.Path(path)
    jsonl_path.parent.mkdir(parents=True, exist_ok=True)

    seen = set()
    if jsonl_path.exists():
        for line in jsonl_path.read_text(encoding="utf-8").splitlines():
            if not line:
                continue
            try:
                record = json.loads(line)
            except json.JSONDecodeError:
                continue
            seen.add((record.get("platform"), record.get("channel"), record.get("doc_id")))

    appended = 0
    with jsonl_path.open("a", encoding="utf-8") as handle:
        for item in items:
            key = (item.platform, item.channel, item.doc_id)
            if key in seen:
                continue
            handle.write(json.dumps(item.__dict__, ensure_ascii=False) + "\n")
            seen.add(key)
            appended += 1
    return appended


def update_commit_pointer(
    state: StateStore,
    platform: str,
    channel: str,
    items: Sequence[CatalogItem],
) -> None:
    if not items:
        return

    dates = [item.published_at for item in items if item.published_at]
    if not dates:
        return

    latest = max(dates)
    key = f"{platform}:{channel}:latest_date"
    state.save_progress("catalog", key, latest)
