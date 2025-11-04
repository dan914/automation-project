import pathlib
from ..utils.io import jsonl_iter, write_jsonl, ensure_dir
from ..utils.text import normalize_text, mask_urls_users, compress_repetitions, emoji_ratio
from ..utils.lang import detect_ko_prob
from ..utils.hashing import user_hash

def pass_gate(r: dict, cfg: dict) -> bool:
    gate_cfg = cfg.get("gate", {})
    t = (r.get("text") or "").strip()
    if not t:
        return False
    lang_res = detect_ko_prob(t)
    lang_prob = lang_res.prob if getattr(lang_res, 'lang', None) == "ko" else 0.0
    if lang_prob < float(gate_cfg.get("lang_threshold", 0.0)):
        return False
    is_sub = r.get("type") == "subtitle"
    lo = gate_cfg.get("subtitle_len_min") if is_sub else gate_cfg.get("chat_len_min")
    hi = gate_cfg.get("subtitle_len_max") if is_sub else gate_cfg.get("chat_len_max")
    if lo is None or hi is None:
        lo = 1 if is_sub else 1
        hi = 120 if is_sub else 140
    if len(t) < int(lo) or len(t) > int(hi):
        allow = set(gate_cfg.get("allowlist_shorts") or gate_cfg.get("whitelist_shorts") or [])
        if t not in allow:
            return False
    patterns = gate_cfg.get("filter_lyrics_patterns") or gate_cfg.get("drop_lyrics_patterns") or []
    for pat in patterns:
        if pat in t:
            return False
    return True

def transform(r: dict, cfg: dict) -> dict:
    norm_cfg = cfg.get("normalize", {})
    mask_url = bool(norm_cfg.get("mask_url", True))
    mask_user = bool(norm_cfg.get("mask_user", True))
    compress_runs = bool(norm_cfg.get("compress_runs", True))

    text = normalize_text(r.get("text", ""))
    if mask_url or mask_user:
        text = mask_urls_users(text, mask_url=mask_url, mask_user=mask_user)
    if compress_runs:
        text = compress_repetitions(text)
    r["text"] = text

    meta = dict(r.get("meta") or {})
    if r.get("type") == "chat":
        salt = cfg.get("security", {}).get("username_salt") or cfg.get("project", {}).get("salt", "")
        user = meta.get("user") or meta.get("author") or ""
        if user:
            r["user_hash"] = user_hash(user, salt)
    meta["emoji_ratio"] = emoji_ratio(text)
    r["meta"] = meta
    return r

def run_clean(inp_dir: str, out_dir: str, cfg: dict):
    inp = pathlib.Path(inp_dir)
    out = pathlib.Path(out_dir)
    ensure_dir(out)
    for p in inp.rglob("*.jsonl"):
        recs = [transform(r, cfg) for r in jsonl_iter(str(p)) if pass_gate(r, cfg)]
        if not recs:
            continue
        dest = out / p.name
        write_jsonl(dest, recs)
