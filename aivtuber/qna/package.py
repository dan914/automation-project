from __future__ import annotations

import json
import pathlib
import random
from typing import Any, Dict, Iterable, List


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


def _to_chat_turns(item: Dict[str, Any]) -> List[Dict[str, str]]:
    if isinstance(item.get("messages"), list):
        turns: list[dict[str, str]] = []
        for message in item["messages"]:
            role = message.get("role") or message.get("from") or ""
            content = message.get("content") or message.get("value") or ""
            if role.lower() in {"user", "human"}:
                turns.append({"role": "user", "content": content})
            elif role.lower() in {"assistant", "bot"}:
                turns.append({"role": "assistant", "content": content})
        return turns

    question = item.get("q") or item.get("question")
    answer = item.get("a") or item.get("answer")
    turns = []
    if question:
        turns.append({"role": "user", "content": str(question)})
    if answer:
        turns.append({"role": "assistant", "content": str(answer)})
    return turns


def _to_sharegpt(turns: List[Dict[str, str]]) -> Dict[str, Any]:
    conversations = []
    for turn in turns:
        origin = "human" if turn["role"] == "user" else "assistant"
        conversations.append({"from": origin, "value": turn["content"]})
    return {"conversations": conversations}


def _to_chatml(turns: List[Dict[str, str]]) -> Dict[str, Any]:
    return {"messages": turns}


def package_qna(
    in_jsonl: str,
    out_dir: str,
    fmt: str = "sharegpt",
    seed: int = 17,
    val_ratio: float = 0.05,
) -> Dict[str, Any]:
    turns_iter = (_to_chat_turns(obj) for obj in _iter_jsonl(pathlib.Path(in_jsonl)))
    items: list[dict] = []
    for turns in turns_iter:
        if not turns:
            continue
        if fmt == "sharegpt":
            items.append(_to_sharegpt(turns))
        elif fmt == "chatml":
            items.append(_to_chatml(turns))
        else:
            raise ValueError(f"Unsupported format: {fmt}")

    random.Random(seed).shuffle(items)
    total = len(items)
    val_count = max(1, int(total * val_ratio)) if total else 0
    val_split = items[:val_count]
    train_split = items[val_count:]

    out_path = pathlib.Path(out_dir)
    out_path.mkdir(parents=True, exist_ok=True)

    def _write(path: pathlib.Path, data: Iterable[dict]) -> None:
        with path.open("w", encoding="utf-8") as handle:
            for record in data:
                handle.write(json.dumps(record, ensure_ascii=False) + "\n")

    _write(out_path / "train.jsonl", train_split)
    _write(out_path / "val.jsonl", val_split)

    return {
        "train": str(out_path / "train.jsonl"),
        "val": str(out_path / "val.jsonl"),
        "count": total,
        "format": fmt,
    }


def main() -> None:  # pragma: no cover - CLI utility
    import argparse

    parser = argparse.ArgumentParser(
        description="Package QnA JSONL into SFT-ready format (ShareGPT or ChatML)."
    )
    parser.add_argument("--input", default="qna/links.jsonl")
    parser.add_argument("--out-dir", default="sft")
    parser.add_argument("--format", choices=["sharegpt", "chatml"], default="sharegpt")
    parser.add_argument("--val-ratio", type=float, default=0.05)
    parser.add_argument("--seed", type=int, default=17)
    args = parser.parse_args()

    result = package_qna(args.input, args.out_dir, fmt=args.format, seed=args.seed, val_ratio=args.val_ratio)
    print(result)


if __name__ == "__main__":  # pragma: no cover
    main()
