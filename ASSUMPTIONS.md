# Assumptions

- Python 3.11 environment. External CLIs (`yt-dlp`, `TwitchDownloaderCLI`) may be installed system-wide.
- For offline tests, we rely on `sample_data/` and skip network calls.
- Token estimate uses a rough heuristic `≈ len(text)/2.5` prior to tokenizer finalization.
- Quality weights, caps, and windows follow the agreed defaults and are exposed in `config/config.yaml`.