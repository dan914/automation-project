import sys
from pathlib import Path
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from aivtuber.catalog.twitch_refresh import refresh_twitch
from aivtuber.orch.state import StateStore

html = (
    '<a href="https://www.twitch.tv/videos/123">A</a>'
    '<a href="https://www.twitch.tv/videos/456">B</a>'
    '{"__typename":"Video","id":"123","publishedAt":"2024-03-10T12:00:00Z"}'
    '{"__typename":"Video","id":"456","publishedAt":"2023-12-31T05:00:00Z"}'
)

def fake_fetch(url: str) -> str:
    return html

with TemporaryDirectory() as td:
    base = Path(td)
    out = base / "videos.jsonl"
    state = StateStore(str(base / "state.sqlite"))
    first = refresh_twitch("channelX", str(out), state, since="2024-01-01", fetch_html=fake_fetch)
    second = refresh_twitch("channelX", str(out), state, since="2024-01-01", fetch_html=fake_fetch)
    print("first", first)
    print("second", second)
    if out.exists():
        print("out contents:\n", out.read_text())
    print("state log:", state.audit_rows())
