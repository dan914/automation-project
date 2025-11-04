from __future__ import annotations
from ..utils.io import jsonl_read, jsonl_write
from simhash import Simhash
from collections import defaultdict

def _sig(text: str) -> int:
    # simple 3-gram hashing
    k = 3
    shingles = [text[i:i+k] for i in range(max(0, len(text)-k+1))] or [text]
    return Simhash(shingles).value

def dedup_file(in_path: str, out_path: str, threshold: int = 3):
    """Remove near-duplicates by simhash Hamming distance <= threshold."""
    rows = jsonl_read(in_path)
    seen = []
    out = []
    for r in rows:
        s = _sig(r["text"])
        keep = True
        for ps, _ in seen[-10000:]:  # sliding window
            if bin(ps ^ s).count("1") <= threshold:
                keep = False
                break
        if keep:
            seen.append((s, r))
            out.append(r)
    jsonl_write(out_path, out)
    return out_path