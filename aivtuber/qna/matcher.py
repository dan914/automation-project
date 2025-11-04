from __future__ import annotations
import math
from typing import List, Dict
from sklearn.cluster import DBSCAN
from rapidfuzz import fuzz
from ..utils.io import jsonl_read, jsonl_write

QUESTION_TOKENS = ["?", "왜", "어떻게", "뭐", "몇", "어디", "누가", "가능", "되나요"]

def _is_question(text: str) -> bool:
    return "?" in text or any(tok in text for tok in QUESTION_TOKENS)

def match_qna(subs_path: str, chat_path: str, out_path: str, window_before: float, window_after: float, conf_thr: float=0.8):
    subs = jsonl_read(subs_path)
    chat = jsonl_read(chat_path)

    # Build time-indexed chat
    chat_sorted = sorted(chat, key=lambda x: float(x.get("ts") or 0.0))
    results = []
    for s in subs:
        ts = float(s.get("ts") or 0.0)
        # find chat in window
        window = [c for c in chat_sorted if ts-window_before <= float(c.get("ts") or 0.0) <= ts+window_after]
        if not window:
            continue
        # heuristic: keep question-like or high token overlap with subtitle
        qcands = [c for c in window if _is_question(c.get("text",""))]
        if not qcands:
            qcands = window[:5]  # top-5 nearby fallback
        # confidence: lexical overlap
        confs = [fuzz.partial_ratio(c.get("text",""), s.get("text",""))/100.0 for c in qcands]
        conf = max(confs) if confs else 0.0
        if conf >= conf_thr:
            results.append({
                "query_chat_ids": [id(c) for c in qcands],
                "answer_sub_ids": [id(s)],
                "confidence": round(conf, 3)
            })
    jsonl_write(out_path, results)
    return out_path