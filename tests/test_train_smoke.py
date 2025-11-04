import subprocess
import sys
import pathlib


def test_sft_argparse_and_dry_run(tmp_path, monkeypatch):
    project_root = pathlib.Path(__file__).resolve().parents[1]
    sft_dir = tmp_path / "sft"
    sft_dir.mkdir(parents=True, exist_ok=True)
    (sft_dir / "train.jsonl").write_text(
        '{"conversations":[{"from":"human","value":"안녕?"},{"from":"assistant","value":"안녕하세요"}]}\n',
        encoding="utf-8",
    )
    (sft_dir / "val.jsonl").write_text(
        '{"conversations":[{"from":"human","value":"이름?"},{"from":"assistant","value":"버튜버"}]}\n',
        encoding="utf-8",
    )
    monkeypatch.chdir(tmp_path)
    cp = subprocess.run(
        [
            sys.executable,
            str(project_root / "train/sft.py"),
            "--model",
            "openai-community/gpt2",
            "--train-file",
            str(sft_dir / "train.jsonl"),
            "--val-file",
            str(sft_dir / "val.jsonl"),
            "--output",
            str(tmp_path / "runs/sft"),
            "--dry-run",
        ],
        capture_output=True,
        text=True,
    )
    assert "dry_run_ok" in cp.stdout


def test_lora_argparse_and_dry_run(tmp_path, monkeypatch):
    project_root = pathlib.Path(__file__).resolve().parents[1]
    sft_dir = tmp_path / "sft"
    sft_dir.mkdir(parents=True, exist_ok=True)
    (sft_dir / "train.jsonl").write_text(
        '{"conversations":[{"from":"human","value":"안녕?"},{"from":"assistant","value":"안녕하세요"}]}\n',
        encoding="utf-8",
    )
    (sft_dir / "val.jsonl").write_text(
        '{"conversations":[{"from":"human","value":"이름?"},{"from":"assistant","value":"버튜버"}]}\n',
        encoding="utf-8",
    )
    monkeypatch.chdir(tmp_path)
    cp = subprocess.run(
        [
            sys.executable,
            str(project_root / "train/lora.py"),
            "--model",
            "openai-community/gpt2",
            "--train-file",
            str(sft_dir / "train.jsonl"),
            "--val-file",
            str(sft_dir / "val.jsonl"),
            "--output",
            str(tmp_path / "runs/lora"),
            "--dry-run",
        ],
        capture_output=True,
        text=True,
    )
    assert "dry_run_ok" in cp.stdout


def test_dpo_argparse_and_dry_run(tmp_path, monkeypatch):
    project_root = pathlib.Path(__file__).resolve().parents[1]
    prefs = tmp_path / "sft/prefs.jsonl"
    prefs.parent.mkdir(parents=True, exist_ok=True)
    prefs.write_text('{"prompt":"Q","chosen":"A1","rejected":"A2"}\n', encoding="utf-8")
    monkeypatch.chdir(tmp_path)
    cp = subprocess.run(
        [
            sys.executable,
            str(project_root / "train/dpo.py"),
            "--prefs-file",
            str(prefs),
            "--dry-run",
        ],
        capture_output=True,
        text=True,
    )
    assert "dry_run_ok" in cp.stdout
