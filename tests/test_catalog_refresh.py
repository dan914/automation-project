from aivtuber.catalog.twitch_refresh import refresh_twitch
from aivtuber.catalog.youtube_refresh import refresh_youtube_channel
from aivtuber.orch.state import StateStore


def test_youtube_refresh_incremental(tmp_path):
    out = tmp_path / "videos.jsonl"
    state = StateStore(str(tmp_path / "state.sqlite"))

    def fake_fetch(url: str):  # noqa: ARG001 - deterministic fixture
        return {
            "entries": [
                {"id": "AAA111", "upload_date": "20240102"},
                {"id": "BBB222", "upload_date": "20240215"},
                {"id": "CCC333", "upload_date": "20231010"},
            ]
        }

    appended = refresh_youtube_channel(
        "@handle",
        str(out),
        state,
        since="2024-01-01",
        fetch_json=fake_fetch,
    )
    assert appended == 2
    appended_again = refresh_youtube_channel(
        "@handle",
        str(out),
        state,
        since="2024-01-01",
        fetch_json=fake_fetch,
    )
    assert appended_again == 0

    def fake_fetch2(url: str):  # noqa: ARG001
        return {
            "entries": [
                {"id": "AAA111", "upload_date": "20240102"},
                {"id": "BBB222", "upload_date": "20240215"},
                {"id": "DDD444", "upload_date": "20240909"},
            ]
        }

    appended_new = refresh_youtube_channel(
        "@handle",
        str(out),
        state,
        since="2024-01-01",
        fetch_json=fake_fetch2,
    )
    assert appended_new == 1


def test_twitch_refresh_parse_and_dedup(tmp_path):
    out = tmp_path / "videos.jsonl"
    state = StateStore(str(tmp_path / "state.sqlite"))

    html = (
        '<a href="https://www.twitch.tv/videos/123">A</a>'
        '<a href="https://www.twitch.tv/videos/456">B</a>'
        '{"__typename":"Video","id":"123","publishedAt":"2024-03-10T12:00:00Z"}'
        '{"__typename":"Video","id":"456","publishedAt":"2023-12-31T05:00:00Z"}'
    )

    def fake_fetch(url: str) -> str:  # noqa: ARG001
        return html

    appended = refresh_twitch(
        "channelX",
        str(out),
        state,
        since="2024-01-01",
        fetch_html=fake_fetch,
        include_clips=False,
    )
    assert appended == 1
    appended_again = refresh_twitch(
        "channelX",
        str(out),
        state,
        since="2024-01-01",
        fetch_html=fake_fetch,
        include_clips=False,
    )
    assert appended_again == 0
