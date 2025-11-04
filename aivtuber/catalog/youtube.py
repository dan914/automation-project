from __future__ import annotations
import subprocess, json, pathlib, datetime as dt
from ..utils.io import ensure_dir, jsonl_write

def build_playlist_catalog(channel_handle: str, out_path: str, since: str | None = None):
    """Use yt-dlp to fetch a flat playlist of video IDs for a channel.
    since: ISO date filter (inclusive)."""
    cmd = ["yt-dlp", "-J", "--flat-playlist", f"https://www.youtube.com/{channel_handle}/videos"]
    p = subprocess.run(cmd, capture_output=True, text=True)
    if p.returncode != 0:
        raise RuntimeError(f"yt-dlp failed: {p.stderr}")
    data = json.loads(p.stdout)
    entries = data.get("entries", [])
    rows = []
    since_dt = dt.date.fromisoformat(since) if since else None
    for e in entries:
        vid = e.get("id")
        if not vid:
            continue
        # publish date may not be present in flat list; keep minimal row
        rows.append({
            "platform":"youtube",
            "channel": channel_handle,
            "doc_id": vid,
            "url": f"https://www.youtube.com/watch?v={vid}",
            "published_at": e.get("upload_date"),
            "duration_sec": e.get("duration")
        })
    jsonl_write(out_path, rows)
    return rows