import pathlib, json, subprocess, tempfile
from ..utils.io import ensure_dir, write_jsonl

def ingest_twitch_chat(vod_id: str, channel: str, dest: pathlib.Path, cfg: dict):
    # Prefer TwitchDownloaderCLI if available; otherwise try chat-downloader
    records = []
    try:
        tmp = tempfile.NamedTemporaryFile(delete=False, suffix=".json")
        tmp.close()
        cmd = ["TwitchDownloaderCLI", "chatdownload", "--id", vod_id, "-o", tmp.name]
        proc = subprocess.run(cmd, capture_output=True, text=True)
        proc.check_returncode()
        with open(tmp.name, "r", encoding="utf-8") as f:
            data = json.load(f)
        for m in data.get("comments", []):
            body = (m.get("message") or {}).get("body","")
            if not body:
                continue
            ts = float(m.get("content_offset_seconds", 0.0))
            user = (m.get("commenter") or {}).get("display_name","")
            records.append({
                "platform":"twitch",
                "channel": channel,
                "doc_id": vod_id,
                "type":"chat",
                "lang":"ko",
                "ts": ts,
                "user_hash": None,
                "text": body,
                "meta":{"is_manual_sub": False, "emoji_ratio":0.0, "dup_score":0.0, "bucket":"talk", "user": user}
            })
    except Exception:
        from chat_downloader import ChatDownloader
        url = f"https://www.twitch.tv/videos/{vod_id}"
        chat = ChatDownloader().get_chat(url)
        for m in chat:
            txt = m.get("message") or ""
            if not txt: continue
            ts = m.get("time_in_seconds") or 0.0
            user = (m.get("author",{}) or {}).get("name","")
            records.append({
                "platform":"twitch",
                "channel": channel,
                "doc_id": vod_id,
                "type":"chat",
                "lang":"ko",
                "ts": float(ts),
                "user_hash": None,
                "text": txt,
                "meta":{"is_manual_sub": False, "emoji_ratio":0.0, "dup_score":0.0, "bucket":"talk", "user": user}
            })
    ensure_dir(dest.parent)
    write_jsonl(dest, records)
