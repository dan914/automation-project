import json
import os
import pathlib

from aivtuber.policy.pii import rotate_salt, salt_status, set_salt
from aivtuber.policy.takedown import apply_takedowns, register_takedown, write_audit_report, audit_events


def _write_jsonl(path: pathlib.Path, rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as handle:
        for row in rows:
            handle.write(json.dumps(row, ensure_ascii=False) + "\n")


def test_takedown_register_apply_audit(tmp_path, monkeypatch):
    data_root = tmp_path / "data"
    for stage in ("raw", "clean", "curated"):
        (data_root / stage).mkdir(parents=True, exist_ok=True)

    rows = [
        {"platform": "youtube", "channel": "@c", "doc_id": "VID1", "text": "hello", "meta": {}},
        {"platform": "youtube", "channel": "@c", "doc_id": "VID2", "text": "world", "meta": {}},
    ]
    _write_jsonl(data_root / "raw" / "v1.jsonl", rows)
    _write_jsonl(data_root / "clean" / "v2.jsonl", rows)
    _write_jsonl(data_root / "curated" / "v3.jsonl", rows)

    monkeypatch.chdir(tmp_path)
    db_path = str(tmp_path / "data/policy/takedown.sqlite")

    request_id = register_takedown("https://source", "copyright", ["VID1"], db_path=db_path)
    actions = apply_takedowns(request_id, "soft", ["raw", "clean", "curated"], db_path=db_path)
    assert actions >= 1

    masked_row = json.loads((data_root / "clean" / "v2.jsonl").read_text(encoding="utf-8").splitlines()[0])
    assert masked_row["text"] == "<removed: takedown>"
    assert masked_row["meta"].get("takedown") is True

    events = audit_events(db_path=db_path)
    assert events
    out_csv = tmp_path / "audit/report.csv"
    out_html = tmp_path / "audit/report.html"
    write_audit_report(events, str(out_csv), str(out_html))
    assert out_csv.exists() and out_html.exists()

    request_id2 = register_takedown("https://source2", "privacy", ["VID2"], db_path=db_path)
    actions2 = apply_takedowns(request_id2, "hard", ["raw"], db_path=db_path)
    assert actions2 >= 1


def test_pii_status_set_rotate(tmp_path, monkeypatch):
    cfg_dir = tmp_path / "config"
    cfg_dir.mkdir(parents=True, exist_ok=True)
    cfg_path = cfg_dir / "config.yaml"
    cfg_path.write_text("security:\n  username_salt: INITIALSALT0123\n", encoding="utf-8")

    monkeypatch.chdir(tmp_path)
    db_path = tmp_path / "data/policy/pii.sqlite"

    status = salt_status(db_path=str(db_path), cfg_path=str(cfg_path))
    assert "salt_masked" in status

    set_salt("Q" * 20, db_path=str(db_path), cfg_path=str(cfg_path))
    rotated = rotate_salt(db_path=str(db_path), cfg_path=str(cfg_path))
    assert isinstance(rotated, str) and len(rotated) >= 48
