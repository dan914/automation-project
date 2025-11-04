from __future__ import annotations

import csv
import datetime as dt
import json
import pathlib
import time
from statistics import median
from typing import Any, Dict

import yaml

from aivtuber.utils.html_report import write_table_html

DEFAULT_TARGETS = {
    "platform": {},
    "bucket": {"talk": 0.5, "game": 0.35, "guest": 0.15},
}


def _iter_jsonl(path: pathlib.Path):
    with path.open("r", encoding="utf-8") as handle:
        for line in handle:
            line = line.strip()
            if not line:
                continue
            try:
                yield json.loads(line)
            except json.JSONDecodeError:
                continue


def _infer_bucket(record: Dict[str, Any]) -> str:
    candidate = record.get("bucket") or (record.get("meta") or {}).get("bucket")
    if candidate:
        return str(candidate).lower()

    title = (record.get("title") or (record.get("meta") or {}).get("title") or "").lower()
    tags = record.get("tags") or []
    joined_tags = " ".join(tags).lower() if isinstance(tags, list) else str(tags).lower()
    text = (record.get("text") or "").lower()
    hint = " ".join([title, joined_tags, text])

    guest_keywords = ["guest", "게스트", "합방", "collab"]
    if any(keyword in hint for keyword in guest_keywords):
        return "guest"
    game_keywords = ["game", "게임", "플레이", "랭크", "배그", "롤", "valorant", "발로란트"]
    if any(keyword in hint for keyword in game_keywords):
        return "game"
    return "talk"


def _period_bucket(record: Dict[str, Any]) -> str:
    ts = record.get("ts")
    if isinstance(ts, (int, float)) and ts > 0:
        return dt.datetime.utcfromtimestamp(ts).strftime("%Y-%m")
    published = (
        record.get("published_at")
        or (record.get("meta") or {}).get("published_at")
        or ""
    )
    if isinstance(published, str) and len(published) >= 7:
        return published[:7]
    return "unknown"


def _token_proxy(text: str | None) -> int:
    if not text:
        return 1
    return max(1, len(text.split()))


def compute_distribution(in_dir: str) -> Dict[str, Any]:
    root = pathlib.Path(in_dir)
    counts: Dict[str, Dict[Any, int]] = {
        "platform": {},
        "bucket": {},
        "channel": {},
        "platform_bucket": {},
        "channel_bucket": {},
        "period_bucket": {},
    }
    total_tokens = 0

    for path in root.rglob("*.jsonl"):
        for record in _iter_jsonl(path):
            tokens = _token_proxy(record.get("text"))
            platform = record.get("platform") or (record.get("meta") or {}).get("platform") or "unknown"
            channel = record.get("channel") or "unknown"
            bucket = _infer_bucket(record)
            period = _period_bucket(record)

            counts["platform"][platform] = counts["platform"].get(platform, 0) + tokens
            counts["bucket"][bucket] = counts["bucket"].get(bucket, 0) + tokens
            counts["channel"][channel] = counts["channel"].get(channel, 0) + tokens
            counts["platform_bucket"][(platform, bucket)] = (
                counts["platform_bucket"].get((platform, bucket), 0) + tokens
            )
            counts["channel_bucket"][(channel, bucket)] = (
                counts["channel_bucket"].get((channel, bucket), 0) + tokens
            )
            counts["period_bucket"][period] = counts["period_bucket"].get(period, 0) + tokens
            total_tokens += tokens

    return {"counts": counts, "total_tokens": total_tokens}


def _normalize(targets: Dict[str, float]) -> Dict[str, float]:
    if not targets:
        return {}
    total = sum(val for val in targets.values() if val > 0)
    if total <= 0:
        return targets
    return {key: val / total for key, val in targets.items()}


def _uniform(keys: list[str]) -> Dict[str, float]:
    if not keys:
        return {}
    weight = 1.0 / len(keys)
    return {key: weight for key in keys}


def _weights_from_targets(
    current: Dict[str, int],
    targets: Dict[str, float],
    cap_up: float = 3.0,
    cap_down: float = 0.3,
) -> Dict[str, float]:
    if not current:
        return {}
    total = sum(current.values()) or 1
    current_share = {key: value / total for key, value in current.items()}

    if not targets:
        targets = _uniform(list(current.keys()))
    else:
        for key in current_share:
            targets.setdefault(key, 0.0)
    targets = _normalize(targets)

    weights: Dict[str, float] = {}
    for key, share in current_share.items():
        target = targets.get(key, 0.0)
        if share <= 0 and target <= 0:
            weights[key] = 1.0
            continue
        if share <= 0 and target > 0:
            weights[key] = cap_up
            continue
        ratio = target / share if share > 0 else cap_up
        ratio = max(cap_down, min(cap_up, ratio))
        weights[key] = round(float(ratio), 3)
    return weights


def analyze_underrep(
    in_dir: str,
    targets: Dict[str, Any] | None = None,
    html_out: str = "reports/underrep/underrep.html",
    csv_out: str = "reports/underrep/underrep.csv",
    overrides_out: str = "config/sampling_overrides.yaml",
) -> Dict[str, Any]:
    targets = targets or DEFAULT_TARGETS
    stats = compute_distribution(in_dir)
    counts: Dict[str, Dict[Any, int]] = stats["counts"]  # type: ignore[assignment]

    platform_weights = _weights_from_targets(
        counts.get("platform", {}),
        _normalize(targets.get("platform", {})),
    )
    bucket_weights = _weights_from_targets(
        counts.get("bucket", {}),
        _normalize(targets.get("bucket", {})),
    )

    channel_weights: Dict[str, float] = {}
    for channel in counts.get("channel", {}):
        buckets = [bucket for (ch, bucket) in counts.get("channel_bucket", {}) if ch == channel]
        if not buckets:
            channel_weights[channel] = 1.0
            continue
        values = [bucket_weights.get(bucket, 1.0) for bucket in buckets]
        channel_weights[channel] = round(float(median(values)), 3)

    csv_path = pathlib.Path(csv_out)
    csv_path.parent.mkdir(parents=True, exist_ok=True)
    with csv_path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(["dimension", "key", "tokens", "weight"])
        for key, value in counts.get("platform", {}).items():
            writer.writerow(["platform", key, value, platform_weights.get(key, 1.0)])
        for key, value in counts.get("bucket", {}).items():
            writer.writerow(["bucket", key, value, bucket_weights.get(key, 1.0)])
        for key, value in counts.get("channel", {}).items():
            writer.writerow(["channel", key, value, channel_weights.get(key, 1.0)])

    rows = []
    for key, value in counts.get("platform", {}).items():
        rows.append(["platform", key, value, platform_weights.get(key, 1.0)])
    for key, value in counts.get("bucket", {}).items():
        rows.append(["bucket", key, value, bucket_weights.get(key, 1.0)])
    for key, value in counts.get("channel", {}).items():
        rows.append(["channel", key, value, channel_weights.get(key, 1.0)])

    write_table_html(
        html_out,
        headers=["dimension", "key", "tokens", "weight"],
        rows=rows,
        title="UnderRep Analyzer",
    )

    overrides = {
        "version": 1,
        "updated_at": int(time.time()),
        "weights": {
            "platform": platform_weights,
            "bucket": bucket_weights,
            "channel": channel_weights,
        },
        "caps": {
            "default_cap_tokens": 1_000_000,
            "channel_caps": {},
        },
    }

    overrides_path = pathlib.Path(overrides_out)
    overrides_path.parent.mkdir(parents=True, exist_ok=True)
    with overrides_path.open("w", encoding="utf-8") as handle:
        yaml.safe_dump(overrides, handle, allow_unicode=True, sort_keys=False)

    return {
        "html": html_out,
        "csv": csv_out,
        "overrides": overrides_out,
        "weights": overrides["weights"],
        "total_tokens": stats.get("total_tokens", 0),
    }
