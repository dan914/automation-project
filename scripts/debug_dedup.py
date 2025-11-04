import sys
from pathlib import Path
from tempfile import TemporaryDirectory
import sqlite3
import json

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from aivtuber.dedup.global_pipeline import dedup_global

rows1 = [
    {"channel": "c1", "text": "안녕하세요 오늘은 방송을 시작합니다"},
    {"channel": "c1", "text": "지금부터 수다 떠는 시간입니다"},
]
rows2 = [
    {"channel": "c2", "text": "안녕하세요 오늘은 방송을 시작합니다!"},
    {"channel": "c2", "text": "완전히 다른 문장입니다"},
]


def write_jsonl(path: Path, rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")

with TemporaryDirectory() as td:
    base = Path(td)
    clean = base / "data/clean"
    write_jsonl(clean / "a.jsonl", rows1)
    write_jsonl(clean / "b.jsonl", rows2)
    out = base / "out"
    db_path = base / "data/dedup/index.sqlite"
    res = dedup_global(str(clean), str(out), index_db=str(db_path))
    print(res)
    con = sqlite3.connect(str(db_path))
    rows = list(con.execute("SELECT id, minhash, simhash FROM sentences"))
    print('rows in index:', rows)
    con.close()
    for path in out.rglob("*.jsonl"):
        print('file', path.read_text())
