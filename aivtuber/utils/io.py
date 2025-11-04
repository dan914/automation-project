from __future__ import annotations

import json
import pathlib
import typing as T

try:  # pragma: no cover - exercised via runtime environment
    import orjson
except ModuleNotFoundError:  # pragma: no cover - fallback for slimmer installs
    orjson = None


def _dumps(obj: T.Any) -> bytes:
    if orjson is not None:
        return orjson.dumps(obj)
    return json.dumps(obj, ensure_ascii=False).encode("utf-8")


def _loads(buf: bytes | bytearray | str) -> T.Any:
    if orjson is not None:
        return orjson.loads(buf)
    if isinstance(buf, (bytes, bytearray)):
        buf = buf.decode("utf-8")
    return json.loads(buf)

def ensure_dir(p: str | pathlib.Path) -> None:
    pathlib.Path(p).mkdir(parents=True, exist_ok=True)

def jsonl_write(path: str | pathlib.Path, rows: T.Iterable[dict]) -> None:
    ensure_dir(pathlib.Path(path).parent)
    with open(path, "wb") as f:
        for r in rows:
            f.write(_dumps(r) + b"\n")

def write_jsonl(path: str | pathlib.Path, rows: T.Iterable[dict]) -> None:
    """Compatibility alias for legacy imports."""
    jsonl_write(path, rows)

def jsonl_read(path: str | pathlib.Path) -> list[dict]:
    out = []
    with open(path, "rb") as f:
        for line in f:
            if line.strip():
                out.append(_loads(line))
    return out

def jsonl_iter(path: str | pathlib.Path):
    with open(path, "rb") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            yield _loads(line)
