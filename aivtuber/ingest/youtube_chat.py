import pathlib, json
from chat_downloader import ChatDownloader
from ..utils.io import ensure_dir, write_jsonl

def ingest_youtube_chat(url: str, channel: str, dest: pathlib.Path, cfg: dict):
    chat = ChatDownloader().get_chat(url)
    records = []
    for m in chat:
        txt = m.get("message") or ""
        if not txt:
            continue
        ts = m.get("time_in_seconds") or 0.0
        user = (m.get("author",{}) or {}).get("name","")
        records.append({
            "platform":"youtube",
            "channel": channel,
            "doc_id": m.get("video_id") or "",
            "type":"chat",
            "lang":"ko",
            "ts": float(ts),
            "user_hash": None,   # hashed later
            "text": txt,
            "meta":{"is_manual_sub": False, "emoji_ratio":0.0, "dup_score":0.0, "bucket":"talk", "user": user}
        })
    ensure_dir(dest.parent)
    write_jsonl(dest, records)
