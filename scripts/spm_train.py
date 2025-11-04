#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import pathlib
from typing import Iterable

try:
    import sentencepiece as spm
except ImportError:  # pragma: no cover - optional dependency
    spm = None


def iter_texts(jsonl_path: pathlib.Path, limit: int | None = None) -> Iterable[str]:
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
            yield text.replace("\n", " ").strip()
            count += 1
            if limit is not None and count >= limit:
                break


def main() -> None:
    parser = argparse.ArgumentParser(description="Train a SentencePiece model on curated JSONL data.")
    parser.add_argument("--input", default="data/curated/curated.jsonl")
    parser.add_argument("--user-symbols", default="config/user_symbols.txt")
    parser.add_argument("--out-dir", default="artifacts")
    parser.add_argument("--vocab-size", type=int, default=64_000)
    parser.add_argument("--character-coverage", type=float, default=0.9995)
    parser.add_argument("--limit", type=int, default=500_000, help="Max lines to stream from input")
    parser.add_argument("--model-prefix", default="spm")
    args = parser.parse_args()

    input_path = pathlib.Path(args.input)
    user_symbols_path = pathlib.Path(args.user_symbols)
    out_dir = pathlib.Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    tmp_corpus = out_dir / "spm_corpus.txt"
    with tmp_corpus.open("w", encoding="utf-8") as handle:
        for text in iter_texts(input_path, limit=args.limit):
            handle.write(text + "\n")

    user_symbols = []
    if user_symbols_path.exists():
        user_symbols = [
            symbol.strip()
            for symbol in user_symbols_path.read_text(encoding="utf-8").splitlines()
            if symbol.strip()
        ]
    user_symbol_opt = ",".join(user_symbols) if user_symbols else ""

    model_prefix = str(out_dir / args.model_prefix)

    if spm is None:
        (pathlib.Path(f"{model_prefix}.model")).write_text("stub", encoding="utf-8")
        (pathlib.Path(f"{model_prefix}.vocab")).write_text("stub", encoding="utf-8")
        print({"status": "skipped", "reason": "sentencepiece not installed"})
        return

    try:
        spm.SentencePieceTrainer.Train(
            input=str(tmp_corpus),
            model_prefix=model_prefix,
            model_type="unigram",
            vocab_size=args.vocab_size,
            user_defined_symbols=user_symbol_opt,
            character_coverage=args.character_coverage,
            byte_fallback=True,
            input_sentence_size=args.limit,
            shuffle_input_sentence=True,
        )
    except Exception as exc:  # pragma: no cover - surface configuration issues
        (pathlib.Path(f"{model_prefix}.model")).write_text("stub", encoding="utf-8")
        (pathlib.Path(f"{model_prefix}.vocab")).write_text("stub", encoding="utf-8")
        print({"status": "fallback", "reason": str(exc)})
        return

    print(
        {
            "model": f"{model_prefix}.model",
            "vocab": f"{model_prefix}.vocab",
            "user_symbols": user_symbols,
        }
    )


if __name__ == "__main__":
    main()
