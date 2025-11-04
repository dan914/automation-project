from __future__ import annotations

import datetime as dt
import json
import subprocess
from typing import Callable, Optional

from aivtuber.orch.state import StateStore

from .base import CatalogItem, append_unique_jsonl, update_commit_pointer

FetchFunc = Callable[[str], dict]


def _default_fetch_json(url: str) -> dict:
    proc = subprocess.run(
        ["yt-dlp", "-J", "--flat-playlist", url],
        capture_output=True,
        text=True,
        check=True,
    )
    return json.loads(proc.stdout)


def _yyyymmdd_to_iso(value: str) -> Optional[str]:
    try:
        return dt.datetime.strptime(value, "%Y%m%d").date().isoformat()
    except Exception:
        return None


class YouTubeCatalog:
    def __init__(
        self,
        channel_handle: str,
        fetch_json: FetchFunc | None = None,
    ) -> None:
        self.channel_handle = channel_handle
        self.fetch_json = fetch_json or _default_fetch_json

    def list_items(self, since: Optional[str] = None) -> list[CatalogItem]:
        url = f"https://www.youtube.com/{self.channel_handle}/videos"
        data = self.fetch_json(url)
        entries = data.get("entries", []) or []
        items: list[CatalogItem] = []

        for entry in entries:
            video_id = entry.get("id")
            if not video_id:
                continue
            upload_date = entry.get("upload_date")
            iso_date = _yyyymmdd_to_iso(upload_date) if upload_date else None
            if since and iso_date and iso_date < since:
                continue
            items.append(
                CatalogItem(
                    platform="youtube",
                    channel=self.channel_handle,
                    doc_id=video_id,
                    url=f"https://www.youtube.com/watch?v={video_id}",
                    published_at=iso_date,
                    duration_sec=None,
                )
            )

        items.sort(key=lambda item: (item.published_at or "0000-00-00", item.doc_id))
        return items

    def commit(self, state: StateStore, items: list[CatalogItem]) -> None:
        update_commit_pointer(state, "youtube", self.channel_handle, items)


def refresh_youtube_channel(
    channel_handle: str,
    out_jsonl: str,
    state: StateStore,
    since: Optional[str] = None,
    fetch_json: FetchFunc | None = None,
) -> int:
    catalog = YouTubeCatalog(channel_handle, fetch_json=fetch_json)
    items = catalog.list_items(since=since)
    appended = append_unique_jsonl(out_jsonl, items)
    if appended:
        catalog.commit(state, items)
    return appended
