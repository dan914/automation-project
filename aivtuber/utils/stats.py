from __future__ import annotations
import json
from pathlib import Path

from .io import jsonl_iter, ensure_dir
from .token_estimate import approx_tokens


def build_stats(inp_dir: str, out_dir: str) -> str:
    inp = Path(inp_dir)
    out = Path(out_dir)
    ensure_dir(out)

    by_source: dict[tuple[str, str], dict[str, int]] = {}
    for path in inp.rglob("*.jsonl"):
        file_keys: set[tuple[str, str]] = set()
        for rec in jsonl_iter(path):
            key = (rec.get("platform", "?"), rec.get("type", "?"))
            stats = by_source.setdefault(key, {"lines": 0, "tokens": 0, "docs": 0})
            stats["lines"] += 1
            stats["tokens"] += approx_tokens(rec.get("text", ""))
            file_keys.add(key)
        for key in file_keys:
            by_source.setdefault(key, {"lines": 0, "tokens": 0, "docs": 0})
            by_source[key]["docs"] += 1

    data = [
        {"platform": platform, "type": typ, **metrics}
        for (platform, typ), metrics in sorted(by_source.items())
    ]
    dest = out / "by_source.json"
    dest.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    return str(dest)
