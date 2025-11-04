import json
import pathlib
import subprocess
import sys

import pytest

try:
    import sentencepiece  # noqa: F401
except ImportError:
    pytest.skip("sentencepiece not installed", allow_module_level=True)

def _write_sample(tmpdir: pathlib.Path) -> None:
    data = [
        {"text": "안녕하세요 오늘은 토크 방송을 시작합니다"},
        {"text": "게스트와 함께 수다를 떠는 시간"},
        {"text": "게임도 가끔 합니다 배틀그라운드 롤 즐겨요"},
    ]
    curated_dir = tmpdir / "data/curated"
    curated_dir.mkdir(parents=True, exist_ok=True)
    with (curated_dir / "curated.jsonl").open("w", encoding="utf-8") as handle:
        for row in data:
            handle.write(json.dumps(row, ensure_ascii=False) + "\n")
    config_dir = tmpdir / "config"
    config_dir.mkdir(parents=True, exist_ok=True)
    (config_dir / "user_symbols.txt").write_text(
        "<|user|>\n<|assistant|>\n<|endofturn|>\n",
        encoding="utf-8",
    )


def test_spm_train_eval_smoke(tmp_path, monkeypatch):
    _write_sample(tmp_path)
    artifacts = tmp_path / "artifacts"
    project_root = pathlib.Path(__file__).resolve().parents[1]
    monkeypatch.chdir(tmp_path)

    subprocess.run(
        [
            sys.executable,
            str(project_root / "scripts/spm_train.py"),
            "--input",
            str(tmp_path / "data/curated/curated.jsonl"),
            "--user-symbols",
            str(tmp_path / "config/user_symbols.txt"),
            "--out-dir",
            str(artifacts),
            "--vocab-size",
            "320",
            "--limit",
            "100",
        ],
        check=True,
    )
    assert (artifacts / "spm.model").exists()

    subprocess.run(
        [
            sys.executable,
            str(project_root / "scripts/spm_eval.py"),
            "--model",
            str(artifacts / "spm.model"),
            "--input",
            str(tmp_path / "data/curated/curated.jsonl"),
            "--user-symbols",
            str(tmp_path / "config/user_symbols.txt"),
            "--out-json",
            str(artifacts / "spm_eval.json"),
            "--out-html",
            str(artifacts / "spm_eval.html"),
        ],
        check=True,
    )
    assert (artifacts / "spm_eval.json").exists()
    assert (artifacts / "spm_eval.html").exists()
