# aivtuber-corpus

Korean VTuber/streamer **subtitles + chat** corpus pipeline — crawl → clean → score → sample → (Q↔A, meme).  
Designed to run **without official platform APIs**, relying on public third‑party tools:  
- Subtitles: `youtube-transcript-api` (fallback: `yt-dlp --write-auto-sub`)  
- YouTube chat (VOD/live/replay): `chat-downloader`  
- Twitch chat (VOD): `TwitchDownloaderCLI` (or `chat-downloader`)

### Tooling quick reference

- `yt-dlp` ships in `requirements.txt`; install it with `pip install -r requirements.txt` inside the project virtualenv.
- TwitchDownloaderCLI is built from `lay295/TwitchDownloader` using `dotnet publish`. The compiled binary lives at
  `../TwitchDownloader/TwitchDownloaderCLI/bin/Release/net6.0/osx-arm64/publish/TwitchDownloaderCLI`
  and is referenced in `config/config.yaml` under `tools.twitchdownloader_cli`.
- Run the CLI without installing additional runtimes by invoking `DOTNET_ROLL_FORWARD=Major dotnet .../TwitchDownloaderCLI.dll` or symlink the
  publish directory into your `PATH`.

> ⚠️ Respect platform terms and applicable law. This project is provided for private research. Configure rate limits and PII masking in `config/config.yaml`.

## Quickstart
```
make install
python -m aivtuber.cli --help
```

Try the end-to-end **sample demo** (uses `sample_data/` — no network needed):
```
make sample
```

See `docs/plan.md` for the strategy and `DATA_POLICY.md` for guardrails.
## Common ingestion commands

```bash
# YouTube subtitles (by video id)
python -m aivtuber.cli ingest-youtube-subs-cmd --doc-id <VIDEO_ID> --channel @handle

# YouTube chat (VOD or live/replay URL)
python -m aivtuber.cli ingest-youtube-chat-cmd --url https://www.youtube.com/watch?v=<ID> --channel @handle

# YouTube comments (yt-dlp --write-comments)
python -m aivtuber.cli ingest-youtube-comments-cmd --url https://www.youtube.com/watch?v=<ID> --channel @handle

# Twitch chat (by VOD ID)
python -m aivtuber.cli ingest-twitch-chat-cmd --vod-id <VOD_ID> --channel <twitch_channel>
```

## HTML report
```bash
python -m aivtuber.cli stats --in sample_data --out stats
python -m aivtuber.cli report --stats-dir stats --out-html stats/report.html
```

## Operations & QA
- Orchestrator dry-run: `python -m aivtuber.cli orchestrate --dry-run`
- Catalog refresh: `python -m aivtuber.cli catalog-refresh --platform youtube --channel @handle`
- Takedown + PII tooling: `python -m aivtuber.cli takedown-register …`, `takedown-apply`, `pii-show`
- Storage lifecycle: `python -m aivtuber.cli storage-archive --stage curated`
- Global dedup & QA reports: `python -m aivtuber.cli dedup-global`, `qa-flag`, `qa-lyrics`, `report-balance`
- Sampling analytics: `python -m aivtuber.cli underrep-analyze`, `adaptive-caps`
- Q↔A packaging & training templates: `python -m aivtuber.cli qna-package`, scripts under `train/`
