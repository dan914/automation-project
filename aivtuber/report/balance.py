from __future__ import annotations

import collections
import json
import pathlib
from typing import Dict

import matplotlib.pyplot as plt

from aivtuber.qa.heuristics import emoji_ratio
from aivtuber.utils.html_report import write_table_html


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


def _token_count(text: str) -> int:
    return len((text or "").split())


def compute_stats(in_dir: str) -> Dict[str, object]:
    by_channel: dict[str, dict[str, float]] = collections.defaultdict(
        lambda: {
            "lines": 0,
            "tokens": 0,
            "emoji_rate_acc": 0.0,
            "with_text": 0,
            "chat": 0,
            "subtitle_manual": 0,
            "subtitle_total": 0,
        }
    )

    for path in pathlib.Path(in_dir).rglob("*.jsonl"):
        for obj in _iter_jsonl(path):
            channel = obj.get("channel", "unknown")
            kind = obj.get("type", "")
            text = obj.get("text", "")
            stats = by_channel[channel]
            stats["lines"] += 1
            if text:
                stats["tokens"] += _token_count(text)
                stats["emoji_rate_acc"] += emoji_ratio(text)
                stats["with_text"] += 1
            if kind in {"chat", "clip_comment"}:
                stats["chat"] += 1
            subtitle_flag = (obj.get("meta") or {}).get("subtitle_flag")
            if subtitle_flag is not None:
                stats["subtitle_total"] += 1
                if subtitle_flag == "ko_manual":
                    stats["subtitle_manual"] += 1

    rows = []
    for channel, stats in by_channel.items():
        avg_emoji = (
            stats["emoji_rate_acc"] / stats["with_text"] if stats["with_text"] else 0.0
        )
        subtitle_rate = (
            stats["subtitle_manual"] / stats["subtitle_total"] if stats["subtitle_total"] else 0.0
        )
        chat_ratio = stats["chat"] / stats["lines"] if stats["lines"] else 0.0
        rows.append(
            [
                channel,
                int(stats["lines"]),
                int(stats["tokens"]),
                round(avg_emoji, 3),
                round(subtitle_rate, 3),
                round(chat_ratio, 3),
            ]
        )
    rows.sort(key=lambda row: row[2], reverse=True)
    return {"rows": rows}


def plot_top_channels(rows: list[list[object]], out_png: str, top_k: int = 10) -> str:
    labels = [row[0] for row in rows[:top_k]]
    values = [row[2] for row in rows[:top_k]]
    pathlib.Path(out_png).parent.mkdir(parents=True, exist_ok=True)
    plt.figure()
    plt.bar(range(len(labels)), values)
    plt.xticks(range(len(labels)), labels, rotation=45, ha="right")
    plt.ylabel("Tokens")
    plt.title(f"Top {top_k} channels by tokens")
    plt.tight_layout()
    plt.savefig(out_png)
    plt.close()
    return out_png


def generate_balance_report(in_dir: str, out_dir: str, top_k: int = 10) -> Dict[str, object]:
    stats = compute_stats(in_dir)
    rows: list[list[object]] = stats.get("rows", [])  # type: ignore[assignment]
    out_root = pathlib.Path(out_dir)
    out_root.mkdir(parents=True, exist_ok=True)

    html_path = out_root / "balance.html"
    write_table_html(
        str(html_path),
        headers=[
            "channel",
            "lines",
            "tokens",
            "avg_emoji_rate",
            "subtitle_manual_rate",
            "chat_ratio",
        ],
        rows=[[str(cell) for cell in row] for row in rows],
        title="Channel Balance",
    )

    png_path = out_root / "balance_top.png"
    plot_top_channels(rows, str(png_path), top_k=top_k)

    return {"html": str(html_path), "png": str(png_path), "channels": len(rows)}
