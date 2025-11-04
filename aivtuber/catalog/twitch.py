from __future__ import annotations
import csv, pathlib
from ..utils.io import jsonl_write

def catalog_from_vod_csv(csv_path: str, channel: str, out_path: str):
    """Create catalog JSONL from a CSV of Twitch VOD IDs (id,duration_sec,published_at)."""
    rows = []
    with open(csv_path, newline="", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            rows.append({
                "platform":"twitch",
                "channel": channel,
                "doc_id": r["id"],
                "url": f"https://www.twitch.tv/videos/{r['id']}",
                "published_at": r.get("published_at"),
                "duration_sec": int(r.get("duration_sec", "0") or 0),
            })
    jsonl_write(out_path, rows)
    return rows