from aivtuber.clean.pipeline import transform
from aivtuber.utils.config import load_config

def test_user_hash_in_clean():
    cfg = load_config()
    r = {"type":"chat","text":"hi","meta":{"user":"Tester"}}
    out = transform(r, cfg)
    assert out.get("user_hash") is not None
