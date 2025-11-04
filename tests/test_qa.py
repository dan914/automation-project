import json
import pathlib

from aivtuber.qa.review import lyrics_scan, scan_flags


def _write_jsonl(path: pathlib.Path, rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as handle:
        for row in rows:
            handle.write(json.dumps(row, ensure_ascii=False) + "\n")


def test_flag_and_lyrics(tmp_path):
    clean_dir = tmp_path / "data/clean"
    _write_jsonl(
        clean_dir / "x.jsonl",
        [
            {
                "channel": "c",
                "text": "ㅋㅋㅋㅋ🤣🤣 링크 https://t.co/abc 이벤트 쿠폰 할인 대박!",
            },
            {"channel": "c", "text": "일반 대화 문장 하나"},
            {"channel": "c", "text": "♬ 라라라 나나나 ♪"},
        ],
    )

    flags_path = tmp_path / "qa/flags.jsonl"
    result = scan_flags(
        str(clean_dir),
        str(flags_path),
        top_pct=50.0,
        csv_out=str(tmp_path / "qa/flags.csv"),
        html_out=str(tmp_path / "qa/flags.html"),
    )
    assert result["count"] >= 1
    assert flags_path.exists()

    lyrics_result = lyrics_scan(
        str(clean_dir),
        str(tmp_path / "qa/lyrics.csv"),
    )
    assert lyrics_result["rows"] >= 1
