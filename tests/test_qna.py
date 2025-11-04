from aivtuber.qna.matcher import match_qna
from aivtuber.utils.io import jsonl_read
import os, tempfile

def test_qna(tmp_path):
    subs = "sample_data/youtube_subs.jsonl"
    chat = "sample_data/youtube_chat.jsonl"
    out = tmp_path / "links.jsonl"
    match_qna(subs, chat, str(out), 8, 5, 0.0)  # no threshold for test
    res = jsonl_read(out)
    assert isinstance(res, list)