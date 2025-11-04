from __future__ import annotations

import json
import shutil
from pathlib import Path
from typing import List, Optional

import typer
import yaml

from aivtuber.catalog.twitch import catalog_from_vod_csv
from aivtuber.catalog.twitch_refresh import refresh_twitch
from aivtuber.catalog.youtube import build_playlist_catalog
from aivtuber.analysis.underrep import analyze_underrep
from aivtuber.catalog.youtube_refresh import refresh_youtube_channel
from aivtuber.clean.cleaner import clean_file
from aivtuber.dedup.dedup import dedup_file
from aivtuber.dedup.global_pipeline import dedup_global
from aivtuber.ingest.twitch_chat import ingest_twitch_chat as _ingest_twitch_chat
from aivtuber.ingest.youtube_chat import ingest_youtube_chat as _ingest_youtube_chat
from aivtuber.ingest.youtube_comments import ingest_youtube_comments as _ingest_youtube_comments
from aivtuber.ingest.youtube_subs import ingest_youtube_subtitles
from aivtuber.meme.builder import build_meme_lexicon
from aivtuber.orch.scheduler import run_orchestrator
from aivtuber.orch.state import StateStore
from aivtuber.policy.pii import rotate_salt, salt_status, set_salt
from aivtuber.policy.takedown import (
    apply_takedowns,
    audit_events,
    register_takedown,
    write_audit_report,
)
from aivtuber.qna.matcher import match_qna
from aivtuber.qna.package import package_qna
from aivtuber.qa.review import lyrics_scan, scan_flags
from aivtuber.report.balance import generate_balance_report
from aivtuber.sample.adaptive_caps import apply_caps
from aivtuber.sample.sampler import sample_file
from aivtuber.score.quality import score_file
from aivtuber.storage.lifecycle import (
    archive_stage,
    gc_stage,
    scan_stage,
    verify_archive,
)
from aivtuber.utils.config import load_config
from aivtuber.utils.html_report import generate_html
from aivtuber.utils.io import ensure_dir
from aivtuber.utils.logging import get_logger
from aivtuber.utils.stats import build_stats

app = typer.Typer(no_args_is_help=True, help="AIVTuber Corpus Pipeline")
log = get_logger()


def _resolve_cfg(cfg_path: str | None) -> dict:
    return load_config(cfg_path) if cfg_path else load_config()


def _state_store(cfg: dict) -> StateStore:
    state_db = cfg.get("io", {}).get("state_db", "data/state.sqlite")
    return StateStore(state_db)


@app.command()
def orchestrate(
    dry_run: bool = typer.Option(False, help="Only register jobs without running"),
    once: Optional[str] = typer.Option(None, help="Run a single job by schedule name or job id"),
    run_for: Optional[float] = typer.Option(None, help="Run orchestrator for N seconds then exit"),
) -> None:
    run_orchestrator(dry_run=dry_run, once=once, run_for=run_for)


@app.command(name="takedown-register")
def takedown_register(
    source_url: str = typer.Argument(..., help="Original source URL for audit"),
    reason: str = typer.Option(..., help="Takedown reason"),
    doc_ids: str = typer.Option(..., help="Comma-separated doc_id values to remove/mask"),
    db_path: str = typer.Option("data/policy/takedown.sqlite", help="Path to takedown sqlite db"),
) -> None:
    ids = [d.strip() for d in doc_ids.split(",") if d.strip()]
    request_id = register_takedown(source_url, reason, ids, db_path=db_path)
    log.info("takedown.register", request_id=request_id, count=len(ids))
    typer.echo(str(request_id))


@app.command(name="takedown-apply")
def takedown_apply(
    request_id: int = typer.Argument(..., help="Takedown request identifier"),
    mode: str = typer.Option("soft", help="soft masks text; hard removes records", case_sensitive=False),
    stage: List[str] = typer.Option(
        ["clean", "curated"],
        "--stage",
        help="Stages under data/ to traverse (repeatable)",
    ),
    db_path: str = typer.Option("data/policy/takedown.sqlite", help="Path to takedown sqlite db"),
) -> None:
    mode_norm = mode.lower()
    actions = apply_takedowns(request_id, mode_norm, stage, db_path=db_path)
    log.info("takedown.apply", request_id=request_id, mode=mode_norm, actions=actions)
    typer.echo(str(actions))


@app.command(name="audit-list")
def audit_list(
    since: Optional[float] = typer.Option(None, help="Epoch seconds lower bound"),
    out_csv: str = typer.Option("data/policy/audit/report.csv"),
    out_html: str = typer.Option("data/policy/audit/report.html"),
    db_path: str = typer.Option("data/policy/takedown.sqlite", help="Path to takedown sqlite db"),
) -> None:
    rows = audit_events(since_ts=since, db_path=db_path)
    write_audit_report(rows, out_csv, out_html)
    log.info("takedown.audit_report", rows=len(rows), csv=out_csv, html=out_html)
    typer.echo(out_csv)


@app.command(name="pii-show")
def pii_show(cfg_path: str | None = typer.Option(None, "--cfg")) -> None:
    cfg = _resolve_cfg(cfg_path)
    cfg_file = cfg_path or "config/config.yaml"
    status = salt_status(cfg_path=cfg_file)
    typer.echo(json.dumps(status, indent=2, ensure_ascii=False))


@app.command(name="pii-set-salt")
def pii_set_salt(
    new_salt: str = typer.Argument(..., help="Hex/base string for username salt (>=16 chars)"),
    cfg_path: str | None = typer.Option(None, "--cfg"),
) -> None:
    cfg_file = cfg_path or "config/config.yaml"
    set_salt(new_salt, cfg_path=cfg_file)
    typer.echo("ok")


@app.command(name="pii-rotate")
def pii_rotate(cfg_path: str | None = typer.Option(None, "--cfg")) -> None:
    cfg_file = cfg_path or "config/config.yaml"
    salt = rotate_salt(cfg_path=cfg_file)
    typer.echo(salt)


@app.command(name="storage-scan")
def storage_scan(
    stage: str = typer.Argument(..., help="Stage under data/ to hash index (raw/clean/curated)"),
    base_dir: str = typer.Option("data"),
    hash_db: str = typer.Option("data/storage/hash.sqlite"),
) -> None:
    count = scan_stage(stage, base_dir=base_dir, hash_db=hash_db)
    typer.echo(str(count))


@app.command(name="storage-gc")
def storage_gc(
    stage: str = typer.Argument(..., help="Stage under data/ to clean"),
    older_than: int = typer.Option(180, help="Delete files older than N days"),
    apply: bool = typer.Option(False, help="Apply deletions (otherwise dry run)"),
    base_dir: str = typer.Option("data"),
) -> None:
    files = gc_stage(stage, older_than_days=older_than, apply=apply, base_dir=base_dir)
    typer.echo("\n".join(files))


@app.command(name="storage-archive")
def storage_archive(
    stage: str = typer.Argument(..., help="Stage under data/ to archive"),
    base_dir: str = typer.Option("data"),
    archive_dir: str = typer.Option("archives"),
) -> None:
    archive_path = archive_stage(stage, base_dir=base_dir, archive_dir=archive_dir)
    typer.echo(archive_path)


@app.command(name="storage-verify")
def storage_verify(
    manifest: str = typer.Argument(..., help="Path to manifest JSON"),
) -> None:
    summary = verify_archive(manifest)
    typer.echo(json.dumps(summary, indent=2, ensure_ascii=False))


@app.command(name="catalog-refresh")
def catalog_refresh(
    platform: str = typer.Option(..., help="youtube | twitch", case_sensitive=False),
    channel: str = typer.Argument(..., help="Channel handle/name"),
    out: Optional[str] = typer.Option(None, help="Override output JSONL path"),
    since: Optional[str] = typer.Option(None, help="ISO date filter inclusive"),
    include_clips: bool = typer.Option(False, help="Include Twitch clips when platform=twitch"),
    cfg_path: str | None = typer.Option(None, "--cfg"),
) -> None:
    cfg = _resolve_cfg(cfg_path)
    state = _state_store(cfg)
    platform_norm = platform.lower()

    if not out:
        catalog_dir = cfg.get("paths", {}).get("catalog", "data/catalog")
        out = f"{catalog_dir}/{platform_norm}.jsonl"

    if platform_norm == "youtube":
        appended = refresh_youtube_channel(channel, out, state, since=since)
    elif platform_norm == "twitch":
        appended = refresh_twitch(channel, out, state, since=since, include_clips=include_clips)
    else:
        raise typer.BadParameter("Supported platforms: youtube, twitch")

    log.info(
        "catalog.refresh",
        platform=platform_norm,
        channel=channel,
        appended=appended,
        out=out,
    )
    typer.echo(out)


@app.command()
def catalog_youtube(
    channel: str = typer.Argument(..., help="@handle or /c/... path"),
    since: str | None = typer.Option(None, help="ISO date filter (inclusive)"),
    out: str = typer.Option("./data/catalog/youtube.jsonl"),
) -> None:
    rows = build_playlist_catalog(channel, out, since=since)
    log.info("catalog_youtube.done", count=len(rows), out=out)


@app.command()
def catalog_twitch(
    csv: str = typer.Argument(..., help="CSV with id,duration_sec,published_at"),
    channel: str = typer.Argument(..., help="Twitch channel name"),
    out: str = typer.Option("./data/catalog/twitch.jsonl"),
) -> None:
    rows = catalog_from_vod_csv(csv, channel, out)
    log.info("catalog_twitch.done", count=len(rows), out=out, channel=channel)


@app.command()
def ingest_youtube_subs(
    video_id: str = typer.Argument(..., help="YouTube video id"),
    channel: str = typer.Option("unknown", "--channel", "-c"),
    outdir: str = typer.Option("./data/raw/youtube_subs", help="Destination directory"),
    cfg_path: str | None = typer.Option(None, "--cfg"),
) -> None:
    cfg = _resolve_cfg(cfg_path)
    dest = Path(outdir) / f"{video_id}.jsonl"
    ensure_dir(dest.parent)
    ingest_youtube_subtitles(video_id, channel, dest, cfg)
    log.info("ingest_youtube_subs.done", video_id=video_id, out=str(dest))
    typer.echo(str(dest))


@app.command()
def ingest_youtube_chat(
    url: str = typer.Argument(..., help="YouTube watch URL"),
    channel: str = typer.Option("unknown", "--channel", "-c"),
    outdir: str = typer.Option("./data/raw/youtube_chat"),
    cfg_path: str | None = typer.Option(None, "--cfg"),
) -> None:
    cfg = _resolve_cfg(cfg_path)
    vid_name = Path(url).name or "chat"
    if "=" in vid_name:
        vid_name = vid_name.split("=")[-1]
    dest = Path(outdir) / f"{vid_name}.jsonl"
    ensure_dir(dest.parent)
    _ingest_youtube_chat(url=url, channel=channel, dest=dest, cfg=cfg)
    log.info("ingest_youtube_chat.done", url=url, out=str(dest))
    typer.echo(str(dest))


@app.command()
def ingest_youtube_comments(
    url: str = typer.Argument(..., help="YouTube watch URL"),
    channel: str = typer.Option("unknown", "--channel", "-c"),
    outdir: str = typer.Option("./data/raw/comments"),
    cfg_path: str | None = typer.Option(None, "--cfg"),
) -> None:
    cfg = _resolve_cfg(cfg_path)
    vid_name = Path(url).name or "comments"
    if "=" in vid_name:
        vid_name = vid_name.split("=")[-1]
    dest = Path(outdir) / f"{vid_name}.jsonl"
    ensure_dir(dest.parent)
    _ingest_youtube_comments(url=url, channel=channel, dest=dest, cfg=cfg)
    log.info("ingest_youtube_comments.done", url=url, out=str(dest))
    typer.echo(str(dest))


@app.command()
def ingest_twitch_chat(
    vod_id: str = typer.Argument(..., help="Twitch VOD id"),
    channel: str = typer.Option("unknown", "--channel", "-c"),
    outdir: str = typer.Option("./data/raw/twitch_chat"),
    cfg_path: str | None = typer.Option(None, "--cfg"),
) -> None:
    cfg = _resolve_cfg(cfg_path)
    dest = Path(outdir) / f"{vod_id}.jsonl"
    ensure_dir(dest.parent)
    _ingest_twitch_chat(vod_id=vod_id, channel=channel, dest=dest, cfg=cfg)
    log.info("ingest_twitch_chat.done", vod_id=vod_id, out=str(dest))
    typer.echo(str(dest))


@app.command()
def clean(
    in_path: str = typer.Argument(...),
    out_path: str = typer.Argument(...),
    cfg_path: str | None = typer.Option(None, "--cfg"),
) -> None:
    cfg = _resolve_cfg(cfg_path)
    clean_file(in_path, out_path, cfg)
    log.info("clean.done", inp=in_path, out=out_path)


@app.command()
def dedup(in_path: str, out_path: str) -> None:
    dedup_file(in_path, out_path)
    log.info("dedup.done", inp=in_path, out=out_path)


@app.command(name="dedup-global")
def dedup_global_cmd(
    in_dir: str = typer.Argument(..., help="Directory to scan for JSONL files"),
    out_dir: str = typer.Argument(..., help="Output directory for deduplicated files"),
    index_db: str = typer.Option("data/dedup/index.sqlite", help="SQLite index path"),
    jaccard_thr: float = typer.Option(0.9, help="MinHash Jaccard threshold"),
    simhash_thr: float = typer.Option(0.85, help="SimHash similarity threshold"),
) -> None:
    result = dedup_global(
        in_dir,
        out_dir,
        index_db=index_db,
        jaccard_thr=jaccard_thr,
        simhash_thr=simhash_thr,
    )
    log.info("dedup.global", **result)
    typer.echo(json.dumps(result, indent=2, ensure_ascii=False))


@app.command()
def score(
    in_path: str,
    out_path: str,
    cfg_path: str | None = typer.Option(None, "--cfg"),
) -> None:
    cfg = _resolve_cfg(cfg_path)
    weights = cfg.get("weights", {})
    score_file(
        in_path,
        out_path,
        weights={
            "manual_sub": weights.get("manual_sub", 1.0),
            "auto_sub": weights.get("auto_sub", 0.6),
            "chat_base": weights.get("chat_base", 0.7),
        },
    )
    log.info("score.done", inp=in_path, out=out_path)


@app.command()
def sample(
    in_path: str,
    out_path: str,
    target_tokens: int = typer.Option(1_000_000, help="Approx target tokens"),
    cfg_path: str | None = typer.Option(None, "--cfg"),
) -> None:
    cfg = _resolve_cfg(cfg_path)
    sample_file(in_path, out_path, target_tokens, cfg)
    log.info("sample.done", inp=in_path, out=out_path, target_tokens=target_tokens)


@app.command()
def qna(
    subs: str,
    chat: str,
    out_path: str = typer.Option("./data/qna/links.jsonl"),
    cfg_path: str | None = typer.Option(None, "--cfg"),
) -> None:
    cfg = _resolve_cfg(cfg_path)
    qcfg = cfg.get("qna", {})
    match_qna(
        subs,
        chat,
        out_path,
        qcfg.get("window_before_sec", 8),
        qcfg.get("window_after_sec", 5),
        qcfg.get("confidence_threshold", 0.8),
    )
    log.info("qna.done", out=out_path)


@app.command(name="qna-package")
def qna_package(
    input_jsonl: str = typer.Argument(..., help="Source QnA links JSONL"),
    out_dir: str = typer.Option("sft", help="Output directory for packaged data"),
    fmt: str = typer.Option("sharegpt", help="sharegpt or chatml", case_sensitive=False),
    val_ratio: float = typer.Option(0.05, help="Validation holdout ratio"),
    seed: int = typer.Option(17, help="Shuffle seed"),
) -> None:
    fmt_norm = fmt.lower()
    result = package_qna(input_jsonl, out_dir, fmt=fmt_norm, seed=seed, val_ratio=val_ratio)
    log.info("qna.package", **result)
    typer.echo(json.dumps(result, indent=2, ensure_ascii=False))


@app.command(name="qa-flag")
def qa_flag(
    in_dir: str = typer.Argument(..., help="Directory containing curated JSONL files"),
    out_jsonl: str = typer.Option("qa/flags.jsonl", help="Top flagged samples JSONL"),
    top_pct: float = typer.Option(10.0, help="Percent of highest scores to keep"),
    csv_out: str | None = typer.Option(None, help="Optional CSV export path"),
    html_out: str | None = typer.Option(None, help="Optional HTML report path"),
) -> None:
    result = scan_flags(in_dir, out_jsonl, top_pct=top_pct, csv_out=csv_out, html_out=html_out)
    log.info("qa.flag", **{k: v for k, v in result.items() if k != 'rows'})
    typer.echo(json.dumps(result, indent=2, ensure_ascii=False))


@app.command(name="qa-lyrics")
def qa_lyrics(
    in_dir: str = typer.Argument(..., help="Directory containing curated JSONL files"),
    out_csv: str = typer.Option("qa/lyrics.csv", help="Detected lyrics CSV path"),
) -> None:
    result = lyrics_scan(in_dir, out_csv)
    log.info("qa.lyrics", **result)
    typer.echo(json.dumps(result, indent=2, ensure_ascii=False))


@app.command(name="report-balance")
def report_balance(
    in_dir: str = typer.Argument(..., help="Directory of curated JSONL files"),
    out_dir: str = typer.Option("reports/balance", help="Output directory for balance report"),
    top_k: int = typer.Option(10, help="Top K channels for bar chart"),
) -> None:
    result = generate_balance_report(in_dir, out_dir, top_k=top_k)
    log.info("report.balance", **result)
    typer.echo(json.dumps(result, indent=2, ensure_ascii=False))


@app.command(name="underrep-analyze")
def underrep_analyze(
    in_dir: str = typer.Argument(..., help="Directory of curated JSONL files"),
    targets_yaml: str | None = typer.Option(None, help="Optional YAML file with target ratios"),
    html_out: str = typer.Option("reports/underrep/underrep.html", help="HTML report path"),
    csv_out: str = typer.Option("reports/underrep/underrep.csv", help="CSV export path"),
    overrides_out: str = typer.Option("config/sampling_overrides.yaml", help="Sampling overrides YAML"),
) -> None:
    targets = None
    if targets_yaml:
        targets = yaml.safe_load(Path(targets_yaml).read_text(encoding="utf-8"))
    result = analyze_underrep(
        in_dir,
        targets=targets,
        html_out=html_out,
        csv_out=csv_out,
        overrides_out=overrides_out,
    )
    log.info("analysis.underrep", **{k: v for k, v in result.items() if k != 'weights'})
    typer.echo(json.dumps(result, indent=2, ensure_ascii=False))


@app.command(name="adaptive-caps")
def adaptive_caps_cmd(
    overrides_yaml: str = typer.Argument(..., help="Existing sampling overrides YAML"),
    in_dir: str = typer.Argument(..., help="Curated directory to measure tokens"),
    out_yaml: str | None = typer.Option(None, help="Optional output YAML path"),
    base_cap_tokens: int | None = typer.Option(None, help="Override base cap tokens"),
) -> None:
    result = apply_caps(
        overrides_yaml,
        in_dir,
        out_yaml=out_yaml,
        base_cap_tokens=base_cap_tokens,
    )
    log.info("sampling.adaptive_caps", **{k: v for k, v in result.items() if k != 'updated'})
    typer.echo(json.dumps(result, indent=2, ensure_ascii=False))


@app.command()
def meme(in_path: str, out_path: str = "./data/meme/lexicon.jsonl") -> None:
    build_meme_lexicon(in_path, out_path)
    log.info("meme.done", out=out_path)


@app.command()
def stats(inp: str = "sample_data", out: str = "stats") -> None:
    dest = build_stats(inp, out)
    log.info("stats.done", inp=inp, out=out)
    typer.echo(dest)


@app.command()
def report(
    stats_dir: str = typer.Option("stats"),
    out_html: str = typer.Option("stats/report.html"),
) -> None:
    generate_html(stats_dir, out_html)
    log.info("report.done", out=out_html)
    typer.echo(out_html)


@app.command(hidden=True, name="sample-demo")
def sample_demo() -> None:
    """Run a mini offline demo on sample_data (no network access required)."""
    ensure_dir("./data/raw")
    ensure_dir("./data/clean")
    ensure_dir("./data/curated")

    for fname in ("youtube_subs.jsonl", "youtube_chat.jsonl", "twitch_chat.jsonl"):
        shutil.copyfile(f"sample_data/{fname}", f"./data/raw/{fname}")

    cfg = load_config()
    clean_file("./data/raw/youtube_subs.jsonl", "./data/clean/youtube_subs.clean.jsonl", cfg)
    clean_file("./data/raw/youtube_chat.jsonl", "./data/clean/youtube_chat.clean.jsonl", cfg)
    clean_file("./data/raw/twitch_chat.jsonl", "./data/clean/twitch_chat.clean.jsonl", cfg)

    dedup_file("./data/clean/youtube_chat.clean.jsonl", "./data/clean/youtube_chat.dedup.jsonl")

    weights = cfg.get("weights", {})
    score_file(
        "./data/clean/youtube_subs.clean.jsonl",
        "./data/clean/youtube_subs.scored.jsonl",
        weights={
            "manual_sub": weights.get("manual_sub", 1.0),
            "auto_sub": weights.get("auto_sub", 0.6),
            "chat_base": weights.get("chat_base", 0.7),
        },
    )
    score_file(
        "./data/clean/youtube_chat.dedup.jsonl",
        "./data/clean/youtube_chat.scored.jsonl",
        weights={
            "manual_sub": weights.get("manual_sub", 1.0),
            "auto_sub": weights.get("auto_sub", 0.6),
            "chat_base": weights.get("chat_base", 0.7),
        },
    )

    sample_file("./data/clean/youtube_subs.scored.jsonl", "./data/curated/subs.sample.jsonl", 2000, cfg)
    sample_file("./data/clean/youtube_chat.scored.jsonl", "./data/curated/chat.sample.jsonl", 2000, cfg)
    log.info("sample_demo.done", curated="./data/curated")


if __name__ == "__main__":
    app()
