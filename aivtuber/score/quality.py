from __future__ import annotations
from ..utils.io import jsonl_read, jsonl_write
import math, re

def _length_fitness(text: str, typ: str) -> float:
    L = len(text)
    if typ == "subtitle":
        # ideal 15–60
        if L < 5: return 0.0
        return min(1.0, max(0.0, 1 - abs((L-35)/50)))
    else:
        # chat ideal 3–40
        if L < 1: return 0.0
        return min(1.0, max(0.0, 1 - abs((L-20)/40)))

def _emoji_ratio(text: str) -> float:
    # naive: count of non alnum & Hangul
    import re
    non = re.findall(r"[^\w\s\uAC00-\uD7A3]", text)
    return min(1.0, len(non)/max(1,len(text)))

def compute_Q(r: dict, weights: dict) -> float:
    typ = r.get("type")
    is_manual = bool(r.get("meta",{}).get("is_manual_sub"))
    M = (weights["manual_sub"] if (typ=="subtitle" and is_manual) else
         weights["auto_sub"] if typ=="subtitle" else
         weights["chat_base"])
    U = 1.0 - float(r.get("meta",{}).get("dup_score", 0.0))
    L = _length_fitness(r["text"], typ)
    D = 1.0 - _emoji_ratio(r["text"]) * 0.5
    C = float(r.get("meta",{}).get("context_score", 0.5))
    R = 0.0
    # repetition penalty
    if "<rep:" in r["text"]:
        R = 0.3
    Q = 0.25*M + 0.20*U + 0.15*L + 0.15*D + 0.15*C - 0.10*R
    return max(0.0, min(1.0, Q))

def score_file(in_path: str, out_path: str, weights: dict):
    rows = jsonl_read(in_path)
    out = []
    for r in rows:
        r["meta"] = r.get("meta", {})
        r["meta"]["Q"] = compute_Q(r, weights)
        out.append(r)
    jsonl_write(out_path, out)
    return out_path