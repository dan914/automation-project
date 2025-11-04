import pathlib, json, subprocess, tempfile
from youtube_transcript_api import YouTubeTranscriptApi, TranscriptsDisabled, NoTranscriptFound
from ..utils.io import ensure_dir, write_jsonl
from ..utils.text import normalize_text
from ..utils.srt import parse_srt, parse_vtt

def _write_records(doc_id: str, channel: str, segments, is_manual: bool, dest: pathlib.Path):
    records = []
    for start, raw in segments:
        text = normalize_text(raw)
        if not text:
            continue
        records.append({
            "platform":"youtube",
            "channel": channel,
            "doc_id": doc_id,
            "type":"subtitle",
            "lang":"ko",
            "ts": float(start),
            "user_hash": None,
            "text": text,
            "meta":{"is_manual_sub": bool(is_manual), "emoji_ratio":0.0, "dup_score":0.0, "bucket":"talk"}
        })
    ensure_dir(dest.parent)
    write_jsonl(dest, records)

def ingest_youtube_subtitles(doc_id: str, channel: str, dest: pathlib.Path, cfg: dict):
    # First try youtube-transcript-api
    try:
        transcripts = YouTubeTranscriptApi.list_transcripts(doc_id)
        try:
            tr = transcripts.find_manually_created_transcript(["ko"])
            is_manual = True
        except Exception:
            tr = transcripts.find_transcript(["ko"])
            is_manual = False
        segs = []
        for seg in tr.fetch():
            segs.append((seg.get("start",0.0), seg.get("text","")))
        return _write_records(doc_id, channel, segs, is_manual, dest)
    except (TranscriptsDisabled, NoTranscriptFound, Exception):
        pass
    # Fallback: yt-dlp auto subs to SRT/VTT then parse
    tmpd = pathlib.Path(tempfile.mkdtemp(prefix="ytsub_"))
    url = f"https://www.youtube.com/watch?v={doc_id}"
    cmd = ["yt-dlp", "--skip-download", "--write-auto-sub", "--sub-lang", "ko", "--convert-subs", "srt", "-o", str(tmpd / "%(id)s.%(ext)s"), url]
    try:
        subprocess.run(cmd, check=True, capture_output=True, text=True)
    except Exception:
        # try VTT if SRT convert didn't work
        cmd2 = ["yt-dlp", "--skip-download", "--write-auto-sub", "--sub-lang", "ko", "-o", str(tmpd / "%(id)s.%(ext)s"), url]
        subprocess.run(cmd2, check=False, capture_output=True, text=True)
    # Find any .srt or .vtt
    candidates = list(tmpd.glob(f"{doc_id}.*"))
    segs = []
    for fp in candidates:
        txt = fp.read_text(encoding="utf-8", errors="ignore")
        if fp.suffix.lower() == ".srt":
            segs = parse_srt(txt)
            break
        if fp.suffix.lower() == ".vtt":
            segs = parse_vtt(txt)
            break
    if segs:
        return _write_records(doc_id, channel, segs, False, dest)
    # else write empty file
    ensure_dir(dest.parent)
    write_jsonl(dest, [])
