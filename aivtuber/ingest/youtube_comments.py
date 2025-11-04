import pathlib, subprocess, json, tempfile, glob, os
from ..utils.io import ensure_dir, write_jsonl

def ingest_youtube_comments(url: str, channel: str, dest: pathlib.Path, cfg: dict):
    tmpd = tempfile.mkdtemp(prefix="ytc_")
    # yt-dlp can write comments to a JSON alongside infojson for many videos
    cmd = ["yt-dlp", "--skip-download", "--write-comments", "-o", f"{tmpd}/%(id)s.%(ext)s", url]
    subprocess.run(cmd, check=False, capture_output=True, text=True)
    # Find comments JSON
    pats = list(glob.glob(os.path.join(tmpd, "*comments.json")))
    records = []
    for fp in pats:
        try:
            data = json.load(open(fp, "r", encoding="utf-8"))
            # Some formats: {"comments":[{"author":"","text":"...", "timestamp":...}, ...]}
            comments = data.get("comments") or data
            for c in comments:
                txt = c.get("text") or c.get("content") or ""
                if not txt:
                    continue
                ts = c.get("timestamp") or 0.0
                user = c.get("author") or c.get("id") or ""
                records.append({
                    "platform":"youtube",
                    "channel": channel,
                    "doc_id": None,
                    "type":"comment",
                    "lang":"ko",
                    "ts": float(ts) if isinstance(ts, (int,float)) else 0.0,
                    "user_hash": None,
                    "text": txt,
                    "meta":{"is_manual_sub": False, "emoji_ratio":0.0, "dup_score":0.0, "bucket":"talk", "user": user}
                })
        except Exception:
            continue
    ensure_dir(dest.parent)
    write_jsonl(dest, records)
