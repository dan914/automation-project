from aivtuber.dedup.dedup import dedup_file
from aivtuber.utils.io import jsonl_write, jsonl_read
import tempfile, os

def test_dedup_file(tmp_path):
    rows = [
        {"text":"안녕하세요 반가워요","type":"chat","meta":{}},
        {"text":"안녕하세요 반가워요!!","type":"chat","meta":{}},
        {"text":"완전히 다른 문장","type":"chat","meta":{}},
    ]
    p = tmp_path / "in.jsonl"
    jsonl_write(p, rows)
    out = tmp_path / "out.jsonl"
    dedup_file(str(p), str(out))
    res = jsonl_read(out)
    assert len(res) <= 3 and len(res) >= 2