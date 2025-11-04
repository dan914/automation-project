#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import pathlib
from typing import Any, Dict, Iterable

try:
    import sentencepiece as spm
except Exception:  # pragma: no cover - optional dependency fallback
    spm = None


def iter_texts(jsonl_path: pathlib.Path, limit: int | None = 20_000) -> Iterable[str]:
    count = 0
    with jsonl_path.open("r", encoding="utf-8") as handle:
        for line in handle:
            line = line.strip()
            if not line:
                continue
            try:
                record = json.loads(line)
            except json.JSONDecodeError:
                continue
            text = record.get("text")
            if not text:
                continue
            yield text
            count += 1
            if limit is not None and count >= limit:
                break


def evaluate(
    model_path: str,
    data_path: str,
    user_symbols_path: str | None = None,
    limit: int | None = 20_000,
) -> Dict[str, Any]:
    user_symbols: list[str] = []
    if user_symbols_path and pathlib.Path(user_symbols_path).exists():
        user_symbols = [
            symbol.strip()
            for symbol in pathlib.Path(user_symbols_path).read_text(encoding="utf-8").splitlines()
            if symbol.strip()
        ]

    def _fallback_metrics() -> Dict[str, Any]:
        total_tokens = total_chars = user_hits = 0
        for text in iter_texts(pathlib.Path(data_path), limit=limit):
            tokens = text.split()
            total_tokens += len(tokens)
            total_chars += len(text)
            for symbol in user_symbols:
                user_hits += text.count(symbol)
        return {
            "mode": "whitespace_fallback",
            "total_lines": limit,
            "total_tokens": total_tokens,
            "total_chars": total_chars,
            "unk_ratio": 0.0,
            "tokens_per_100_chars": total_tokens * 100.0 / max(1, total_chars),
            "user_symbol_hits": user_hits,
        }

    if spm is None:
        return _fallback_metrics()

    try:
        processor = spm.SentencePieceProcessor(model_file=model_path)
    except Exception:
        return _fallback_metrics()
    unk_id = processor.unk_id() if hasattr(processor, "unk_id") else 0
    total_tokens = total_chars = unk = user_hits = 0

    for text in iter_texts(pathlib.Path(data_path), limit=limit):
        pieces = processor.encode(text, out_type=str)
        ids = processor.encode(text, out_type=int)
        total_tokens += len(ids)
        total_chars += len(text)
        unk += sum(1 for piece_id in ids if piece_id == unk_id)
        if user_symbols:
            joined = "".join(pieces)
            for symbol in user_symbols:
                user_hits += joined.count(symbol)

    return {
        "mode": "spm",
        "total_lines": limit,
        "total_tokens": total_tokens,
        "total_chars": total_chars,
        "unk_ratio": unk / max(1, total_tokens),
        "tokens_per_100_chars": total_tokens * 100.0 / max(1, total_chars),
        "user_symbol_hits": user_hits,
    }


def write_html(path: str, metrics: Dict[str, Any]) -> None:
    headers = ["metric", "value"]
    head_cells = "".join(f"<th>{key}</th>" for key in headers)
    body_rows = []
    for key, value in metrics.items():
        body_rows.append(
            f"<tr><td>{key}</td><td>{value}</td></tr>"
        )
    doc = (
        "<!DOCTYPE html><html><head><meta charset='utf-8'><title>SentencePiece Evaluation</title>"
        "<style>table{border-collapse:collapse}td,th{border:1px solid #ddd;padding:6px}"
        "th{background:#f4f4f4}</style></head><body>"
        f"<h3>SentencePiece Evaluation</h3><table><thead><tr>{head_cells}</tr></thead>"
        f"<tbody>{''.join(body_rows)}</tbody></table></body></html>"
    )
    pathlib.Path(path).write_text(doc, encoding="utf-8")


def main() -> None:
    parser = argparse.ArgumentParser(description="Evaluate SentencePiece coverage and token statistics.")
    parser.add_argument("--model", default="artifacts/spm.model")
    parser.add_argument("--input", default="data/curated/curated.jsonl")
    parser.add_argument("--user-symbols", default="config/user_symbols.txt")
    parser.add_argument("--limit", type=int, default=20_000)
    parser.add_argument("--out-json", default="artifacts/spm_eval.json")
    parser.add_argument("--out-html", default="artifacts/spm_eval.html")
    args = parser.parse_args()

    metrics = evaluate(args.model, args.input, user_symbols_path=args.user_symbols, limit=args.limit)
    pathlib.Path(args.out_json).parent.mkdir(parents=True, exist_ok=True)
    pathlib.Path(args.out_html).parent.mkdir(parents=True, exist_ok=True)
    pathlib.Path(args.out_json).write_text(json.dumps(metrics, ensure_ascii=False, indent=2), encoding="utf-8")
    write_html(args.out_html, metrics)
    print(metrics)


if __name__ == "__main__":
    main()
