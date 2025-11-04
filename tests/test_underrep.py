import json
import pathlib

import yaml

from aivtuber.analysis.underrep import analyze_underrep


def _write_jsonl(path: pathlib.Path, rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as handle:
        for row in rows:
            handle.write(json.dumps(row, ensure_ascii=False) + "\n")


def test_underrep_weights_and_yaml(tmp_path):
    curated_dir = tmp_path / "data/curated"
    _write_jsonl(
        curated_dir / "a.jsonl",
        [
            {
                "platform": "youtube",
                "channel": "chA",
                "bucket": "talk",
                "text": "안녕 반가워요 오늘 이야기 위주로 가볼게요",
            },
            {
                "platform": "youtube",
                "channel": "chA",
                "bucket": "talk",
                "text": "수다 수다",
            },
            {
                "platform": "twitch",
                "channel": "chB",
                "bucket": "talk",
                "text": "수다야",
            },
            {
                "platform": "twitch",
                "channel": "chB",
                "bucket": "game",
                "text": "게임 시작합니다 보자",
            },
        ],
    )

    html_out = tmp_path / "r/underrep.html"
    csv_out = tmp_path / "r/underrep.csv"
    overrides = tmp_path / "config/sampling_overrides.yaml"

    result = analyze_underrep(
        str(curated_dir),
        targets={"bucket": {"talk": 0.4, "game": 0.6}},
        html_out=str(html_out),
        csv_out=str(csv_out),
        overrides_out=str(overrides),
    )
    data = yaml.safe_load(pathlib.Path(result["overrides"]).read_text(encoding="utf-8"))
    bucket_weights = data["weights"]["bucket"]
    assert bucket_weights.get("game", 1.0) > 1.0
    assert html_out.exists()
    assert csv_out.exists()
