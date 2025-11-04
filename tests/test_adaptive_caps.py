import json
import pathlib

import yaml

from aivtuber.sample.adaptive_caps import apply_caps


def _write_jsonl(path: pathlib.Path, rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as handle:
        for row in rows:
            handle.write(json.dumps(row, ensure_ascii=False) + "\n")


def test_adaptive_caps_updates_yaml(tmp_path):
    overrides = tmp_path / "config/sampling_overrides.yaml"
    overrides.parent.mkdir(parents=True, exist_ok=True)
    overrides.write_text("version: 1\ncaps:\n  default_cap_tokens: 1000000\n", encoding="utf-8")

    curated_dir = tmp_path / "data/curated"
    _write_jsonl(
        curated_dir / "x.jsonl",
        [
            {"channel": "chNew", "text": "hello"},
            {"channel": "chMid", "text": " ".join(["t"] * 60000)},
        ],
    )

    result = apply_caps(str(overrides), str(curated_dir))
    data = yaml.safe_load(pathlib.Path(result["out"]).read_text(encoding="utf-8"))
    channel_caps = data["caps"]["channel_caps"]
    assert channel_caps["chNew"] <= channel_caps["chMid"]
    assert {"chNew", "chMid"} <= set(channel_caps.keys())
