from __future__ import annotations

import json
import pathlib
import time
from typing import Any, Dict, Iterable

import yaml

DEFAULT_TIERS = [
    (0, 0.2),
    (5_000, 0.5),
    (20_000, 0.75),
    (100_000, 1.0),
]


def _iter_jsonl(path: pathlib.Path) -> Iterable[dict]:
    with path.open("r", encoding="utf-8") as handle:
        for line in handle:
            line = line.strip()
            if not line:
                continue
            try:
                yield json.loads(line)
            except json.JSONDecodeError:
                continue


def compute_channel_tokens(in_dir: str) -> Dict[str, int]:
    root = pathlib.Path(in_dir)
    totals: Dict[str, int] = {}
    for path in root.rglob("*.jsonl"):
        for record in _iter_jsonl(path):
            channel = record.get("channel") or "unknown"
            text = record.get("text") or ""
            totals[channel] = totals.get(channel, 0) + (len(text.split()) if text else 1)
    return totals


def _tier_factor(tokens: int, tiers: Iterable[tuple[int, float]] = DEFAULT_TIERS) -> float:
    factor = 1.0
    for threshold, weight in tiers:
        if tokens >= threshold:
            factor = weight
        else:
            break
    return float(factor)


def apply_caps(
    overrides_yaml: str,
    in_dir: str,
    out_yaml: str | None = None,
    tiers: Iterable[tuple[int, float]] = DEFAULT_TIERS,
    base_cap_tokens: int | None = None,
) -> Dict[str, Any]:
    with open(overrides_yaml, "r", encoding="utf-8") as handle:
        overrides = yaml.safe_load(handle) or {}

    caps = overrides.setdefault("caps", {})
    base_cap = base_cap_tokens or caps.get("default_cap_tokens", 1_000_000)
    channel_caps = caps.setdefault("channel_caps", {})

    channel_tokens = compute_channel_tokens(in_dir)
    updated: Dict[str, Dict[str, float | int]] = {}
    for channel, tokens in channel_tokens.items():
        factor = _tier_factor(tokens, tiers)
        cap = int(base_cap * factor)
        cap = max(cap, 50_000)
        channel_caps[channel] = cap
        updated[channel] = {"tokens": tokens, "cap": cap, "factor": round(factor, 3)}

    overrides["updated_at"] = int(time.time())
    out_path = pathlib.Path(out_yaml or overrides_yaml)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    with out_path.open("w", encoding="utf-8") as handle:
        yaml.safe_dump(overrides, handle, allow_unicode=True, sort_keys=False)

    return {"out": str(out_path), "updated": updated, "base_cap": base_cap}
