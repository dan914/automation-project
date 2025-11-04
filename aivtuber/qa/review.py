from __future__ import annotations

import csv
import json
import pathlib
from typing import Dict

from aivtuber.qa.heuristics import (
    ad_keyword_score,
    emoji_ratio,
    repetition_ratio,
    spam_score,
    url_density,
)
from aivtuber.utils.html_report import write_table_html

LYRICS_SIGNALS = [
    "[후렴]",
    "[코러스]",
    "[Verse",
    "[Chorus",
    "lyrics",
    "가사",
    "♪",
    "♬",
    "lalala",
    "라라라",
]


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


def _ensure_parent(path: pathlib.Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)


def scan_flags(
    in_dir: str,
    out_jsonl: str,
    top_pct: float = 10.0,
    csv_out: str | None = None,
    html_out: str | None = None,
) -> Dict[str, object]:
    root = pathlib.Path(in_dir)
    rows: list[dict] = []

    for path in root.rglob("*.jsonl"):
        for obj in _iter_jsonl(path):
            text = obj.get("text") or ""
            score = spam_score(text)
            if score <= 0:
                continue
            rows.append(
                {
                    "score": score,
                    "emoji": emoji_ratio(text),
                    "url": url_density(text),
                    "repeat": repetition_ratio(text),
                    "ad": ad_keyword_score(text),
                    "file": str(path),
                    "channel": obj.get("channel", ""),
                    "doc_id": obj.get("doc_id", ""),
                    "text": text[:500],
                }
            )

    if not rows:
        return {"count": 0}

    rows.sort(key=lambda item: item["score"], reverse=True)
    top_k = max(1, int(len(rows) * (top_pct / 100.0)))
    top_rows = rows[:top_k]

    out_path = pathlib.Path(out_jsonl)
    _ensure_parent(out_path)
    with out_path.open("w", encoding="utf-8") as handle:
        for row in top_rows:
            handle.write(json.dumps(row, ensure_ascii=False) + "\n")

    if csv_out:
        csv_path = pathlib.Path(csv_out)
        _ensure_parent(csv_path)
        with csv_path.open("w", encoding="utf-8", newline="") as handle:
            writer = csv.writer(handle)
            writer.writerow(
                ["score", "emoji", "url", "repeat", "ad", "file", "channel", "doc_id", "text"]
            )
            for row in top_rows:
                writer.writerow(
                    [
                        row["score"],
                        row["emoji"],
                        row["url"],
                        row["repeat"],
                        row["ad"],
                        row["file"],
                        row["channel"],
                        row["doc_id"],
                        row["text"],
                    ]
                )

    if html_out:
        rows_for_html = [
            [
                f"{row['score']:.3f}",
                f"{row['emoji']:.3f}",
                f"{row['url']:.3f}",
                f"{row['repeat']:.3f}",
                f"{row['ad']:.3f}",
                row["file"],
                row["channel"],
                row["doc_id"],
                row["text"],
            ]
            for row in top_rows
        ]
        write_table_html(
            html_out,
            headers=[
                "score",
                "emoji",
                "url",
                "repeat",
                "ad",
                "file",
                "channel",
                "doc_id",
                "text",
            ],
            rows=rows_for_html,
            title=f"QA Flags (top {top_pct:.1f}% )",
        )

    return {
        "count": len(top_rows),
        "out": out_jsonl,
        "csv": csv_out,
        "html": html_out,
    }


def lyrics_scan(in_dir: str, out_csv: str) -> Dict[str, object]:
    root = pathlib.Path(in_dir)
    out_path = pathlib.Path(out_csv)
    _ensure_parent(out_path)

    rows = 0
    with out_path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(["file", "channel", "doc_id", "text"])
        for path in root.rglob("*.jsonl"):
            for obj in _iter_jsonl(path):
                text = (obj.get("text") or "")[:500]
                lowered = text.lower()
                if any(signal.lower() in lowered for signal in LYRICS_SIGNALS):
                    writer.writerow(
                        [str(path), obj.get("channel", ""), obj.get("doc_id", ""), text]
                    )
                    rows += 1
    return {"rows": rows, "out": out_csv}
