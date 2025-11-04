from __future__ import annotations
from typing import Iterable, Iterator, Dict, Any

from ..utils.io import jsonl_read, jsonl_write, ensure_dir
from ..utils.lang import detect_ko_prob
from ..utils.hashing import user_hash
from ..utils.token_estimate import approx_tokens
from ..utils.text import normalize_text

def is_lyrics(text: str, patterns: list[str]) -> bool:
    if not text:
        return False
    for p in patterns:
        if p in text:
            return True
    return False

def gate_and_normalize(rows: Iterable[Dict[str, Any]], cfg: dict) -> Iterator[Dict[str, Any]]:
    gate_cfg = cfg.get("gate", {})
    lang_thr = float(gate_cfg.get("lang_threshold", 0.0))
    smin = int(gate_cfg.get("subtitle_len_min", 1))
    smax = int(gate_cfg.get("subtitle_len_max", 10_000))
    cmin = int(gate_cfg.get("chat_len_min", 1))
    cmax = int(gate_cfg.get("chat_len_max", 10_000))
    allow = set(gate_cfg.get("allowlist_shorts") or gate_cfg.get("whitelist_shorts") or [])
    patterns = gate_cfg.get("filter_lyrics_patterns") or gate_cfg.get("drop_lyrics_patterns") or []

    sec_cfg = cfg.get("security", {})
    salt = sec_cfg.get("username_salt") or cfg.get("project", {}).get("salt", "")
    norm_cfg = cfg.get("normalize", {})
    mask_url = bool(norm_cfg.get("mask_url", False))
    mask_user = bool(norm_cfg.get("mask_user", False))
    compress_runs = bool(norm_cfg.get("compress_runs", False))

    for r in rows:
        text = (r.get("text") or "").strip()
        typ = r.get("type")
        if not text:
            continue
        if is_lyrics(text, patterns):
            continue
        l = len(text)
        if typ == "subtitle":
            if not (smin <= l <= smax) and text not in allow:
                continue
        elif typ == "chat":
            if not (cmin <= l <= cmax) and text not in allow:
                continue
        lang_res = detect_ko_prob(text)
        if lang_res.lang != "ko" and lang_res.prob < lang_thr:
            continue
        text_norm = normalize_text(text, mask_url=mask_url, mask_user=mask_user, compress=compress_runs)
        r["text"] = text_norm
        if r.get("user_hash") is None and r.get("meta") and "author" in r["meta"]:
            uname = r["meta"]["author"]
            r["user_hash"] = user_hash(uname, salt)
        r["meta"] = r.get("meta", {})
        r["meta"]["approx_tokens"] = approx_tokens(text_norm)
        yield r

def clean_file(in_path: str, out_path: str, cfg: dict):
    rows = jsonl_read(in_path)
    clean_rows = list(gate_and_normalize(rows, cfg))
    jsonl_write(out_path, clean_rows)
    return out_path
