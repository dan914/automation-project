from aivtuber.clean.cleaner import gate_and_normalize
from aivtuber.utils.io import jsonl_read
import yaml

def test_gate_and_normalize():
    cfg = yaml.safe_load(open("config/config.yaml","r",encoding="utf-8"))
    rows = jsonl_read("sample_data/youtube_subs.jsonl")
    out = list(gate_and_normalize(rows, cfg))
    # lyrics line should be filtered
    texts = [r["text"] for r in out]
    assert not any("노래" in t for t in texts)
    # laughter compressed
    assert any("ㅋㅋ" in t for t in texts)