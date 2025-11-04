from __future__ import annotations
from collections import Counter, defaultdict
import re, datetime as dt
from ..utils.io import jsonl_read, jsonl_write

def ngrams(tokens, n):
    return [" ".join(tokens[i:i+n]) for i in range(len(tokens)-n+1)]

def build_meme_lexicon(in_path: str, out_path: str, top_k: int = 200):
    rows = jsonl_read(in_path)
    # Very simple: top n-grams (2..4) by frequency + heuristic filters
    counter = Counter()
    for r in rows:
        text = r.get("text","")
        toks = re.findall(r"[\w\uAC00-\uD7A3]+", text)
        for n in (2,3,4):
            counter.update(ngrams(toks, n))
    entries = []
    for phrase, freq in counter.most_common(top_k):
        if len(phrase) < 4:  # skip tiny
            continue
        entries.append({
            "phrase": phrase,
            "type": "meme",
            "gloss": "",
            "style": "반말",
            "aliases": [],
            "channel_bias": [],
            "first_seen": dt.date.today().isoformat(),
            "safe_alt": "",
            "nsfw": False,
            "expires": None,
            "freq": freq
        })
    jsonl_write(out_path, entries)
    return out_path