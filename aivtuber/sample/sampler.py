from __future__ import annotations
from ..utils.io import jsonl_read, jsonl_write
import math, random, collections

def softmax(xs, tau=1.0):
    ms = max(xs) if xs else 0.0
    exps = [math.exp((x-ms)/max(1e-6,tau)) for x in xs]
    s = sum(exps) or 1.0
    return [e/s for e in exps]

def sample_file(in_path: str, out_path: str, target_tokens: int, cfg: dict):
    rows = jsonl_read(in_path)
    # per-channel cap
    channel = [ (r.get("channel") or "unknown") for r in rows ]
    per_channel = collections.Counter(channel)
    cap_ratio = cfg["caps"]["channel_ratio_max"]
    total_tokens = sum(int(r.get("meta",{}).get("approx_tokens",1)) for r in rows) or 1
    target = target_tokens

    # compute sampling probs
    tau = cfg["sampling"]["tau"]
    alpha, beta, gamma = cfg["sampling"]["alpha"], cfg["sampling"]["beta"], cfg["sampling"]["gamma"]
    # UnderRepBoost: inverse of channel share
    ch_share = {c: per_channel[c]/max(1,len(rows)) for c in per_channel}
    probs = []
    for r in rows:
        Q = float(r.get("meta",{}).get("Q", 0.5))
        W = 1.0  # simplified; source-specific weight already in Q via M
        c = r.get("channel") or "unknown"
        urb = 1.0 - ch_share.get(c, 0.0)
        score = alpha*Q + beta*W + gamma*urb
        probs.append(score)
    probs = softmax(probs, tau=tau)

    # reservoir-like sampling until reaching target tokens with caps
    out, tokens = [], 0
    per_ch_tokens = collections.Counter()
    while tokens < target and rows:
        i = random.choices(range(len(rows)), weights=probs, k=1)[0]
        r = rows.pop(i)
        p = probs.pop(i)
        ch = r.get("channel") or "unknown"
        # cap check
        if per_ch_tokens[ch] / max(1, tokens) > cap_ratio:
            continue
        t = int(r.get("meta",{}).get("approx_tokens",1))
        out.append(r)
        tokens += t
        per_ch_tokens[ch] += t
    jsonl_write(out_path, out)
    return out_path