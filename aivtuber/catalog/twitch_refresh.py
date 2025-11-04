from __future__ import annotations

import re
from typing import Callable, Optional

from aivtuber.orch.state import StateStore

from .base import CatalogItem, append_unique_jsonl, update_commit_pointer

FetchHTML = Callable[[str], str]


def _default_fetch_html(url: str) -> str:  # pragma: no cover - requires network
    raise RuntimeError(
        "Network fetch is not available in this environment. Provide fetch_html override."
    )


def _to_iso(date_str: str) -> Optional[str]:
    try:
        if len(date_str) >= 10:
            return date_str[:10]
    except Exception:
        return None
    return None


def parse_videos_from_html(html: str) -> list[CatalogItem]:
    video_ids = re.findall(r"twitch\.tv/videos/(\d+)", html)
    items: list[CatalogItem] = []

    for vid in set(video_ids):
        items.append(
            CatalogItem(
                platform="twitch",
                channel="",  # filled later
                doc_id=vid,
                url=f"https://www.twitch.tv/videos/{vid}",
                published_at=None,
                duration_sec=None,
            )
        )

    for blob in re.findall(r"\{\"__typename\":\"Video\".*?\}", html):
        try:
            id_match = re.search(r'"id":\s*"?(\d+)"?', blob)
            date_match = re.search(r'"publishedAt":\s*"([^"]+)"', blob)
            if not id_match:
                continue
            video_id = id_match.group(1)
            iso = _to_iso(date_match.group(1)) if date_match else None
            for item in items:
                if item.doc_id == video_id:
                    item.published_at = iso
        except Exception:
            continue

    return items


def refresh_twitch(
    channel: str,
    out_jsonl: str,
    state: StateStore,
    since: Optional[str] = None,
    fetch_html: FetchHTML | None = None,
    include_clips: bool = False,
) -> int:
    fetch = fetch_html or _default_fetch_html
    urls = [f"https://www.twitch.tv/{channel}/videos"]
    if include_clips:
        urls.append(f"https://www.twitch.tv/{channel}/clips?filter=all&range=all")

    items: list[CatalogItem] = []
    for url in urls:
        html = fetch(url)
        parsed = parse_videos_from_html(html)
        for item in parsed:
            item.channel = channel
        if since:
            parsed = [item for item in parsed if not item.published_at or item.published_at >= since]
        items.extend(parsed)

    items.sort(key=lambda item: (item.published_at or "9999-99-99", item.doc_id))
    appended = append_unique_jsonl(out_jsonl, items)
    if appended:
        update_commit_pointer(state, "twitch", channel, items)
    return appended
