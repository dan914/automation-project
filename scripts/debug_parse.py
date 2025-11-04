import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from aivtuber.catalog.twitch_refresh import parse_videos_from_html

html = (
    '<a href="https://www.twitch.tv/videos/123">A</a>'
    '<a href="https://www.twitch.tv/videos/456">B</a>'
    '{"__typename":"Video","id":"123","publishedAt":"2024-03-10T12:00:00Z"}'
    '{"__typename":"Video","id":"456","publishedAt":"2023-12-31T05:00:00Z"}'
)
items = parse_videos_from_html(html)
print(len(items))
for item in items:
    print(item)
