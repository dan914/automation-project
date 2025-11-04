from aivtuber.meme.builder import build_meme_lexicon
from aivtuber.utils.io import jsonl_read
import tempfile

def test_meme(tmp_path):
    out = tmp_path / "lex.jsonl"
    build_meme_lexicon("sample_data/youtube_chat.jsonl", str(out), top_k=20)
    rows = jsonl_read(out)
    assert len(rows) > 0