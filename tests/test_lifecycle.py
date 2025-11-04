import os
import pathlib
import time

from aivtuber.storage.lifecycle import archive_stage, gc_stage, scan_stage, verify_archive


def _make_file(path: pathlib.Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")


def test_gc_archive_verify(tmp_path, monkeypatch):
    base_dir = tmp_path / "data"
    curated = base_dir / "curated"
    _make_file(curated / "a.jsonl", '{"x":1}\n')
    _make_file(curated / "b.jsonl", '{"x":2}\n')

    old = time.time() - 200 * 86400
    os.utime(curated / "a.jsonl", (old, old))

    monkeypatch.chdir(tmp_path)
    candidates = gc_stage("curated", older_than_days=180, apply=False, base_dir=str(base_dir))
    assert any(c.endswith("a.jsonl") for c in candidates)

    indexed = scan_stage("curated", base_dir=str(base_dir))
    assert indexed >= 2

    archive_path = archive_stage("curated", base_dir=str(base_dir), archive_dir=str(tmp_path / "archives"))
    assert pathlib.Path(archive_path).exists()

    manifest_files = list((tmp_path / "archives").glob("curated-*.manifest.json"))
    assert manifest_files

    summary = verify_archive(str(manifest_files[0]))
    assert set(summary.keys()) == {"ok", "missing", "changed"}
