import json
import pathlib

from aivtuber.dedup.global_pipeline import dedup_global


def _write_jsonl(path: pathlib.Path, rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as handle:
        for row in rows:
            handle.write(json.dumps(row, ensure_ascii=False) + "\n")


def test_global_dedup_basic(tmp_path):
    clean_dir = tmp_path / "data/clean"
    _write_jsonl(
        clean_dir / "a.jsonl",
        [
            {"channel": "c1", "text": "안녕하세요 오늘은 방송을 시작합니다"},
            {"channel": "c1", "text": "지금부터 수다 떠는 시간입니다"},
        ],
    )
    _write_jsonl(
        clean_dir / "b.jsonl",
        [
            {"channel": "c2", "text": "안녕하세요 오늘은 방송을 시작합니다!"},
            {"channel": "c2", "text": "완전히 다른 문장입니다"},
        ],
    )

    out_dir = tmp_path / "out"
    res = dedup_global(
        str(clean_dir),
        str(out_dir),
        index_db=str(tmp_path / "data/dedup/index.sqlite"),
    )
    assert res["files"] == 2
    kept = 0
    for path in out_dir.rglob("*.jsonl"):
        kept += sum(1 for _ in path.open("r", encoding="utf-8"))
    assert kept == 3
