# Data Policy (Private Research)

- PII: Usernames are **hashed with salt**. URLs and handles are masked as `<url>` / `<user>`.
- Copyright: Lyrics/music segments are **filtered** via patterns (`[음악]`, `♪`, `(노래)` etc.).
- Rate/Politeness: Default 1 req/s with exponential backoff. Avoid aggressive parallelism.
- Opt-out: Provide deletion on request by source URL hash. Keep `catalog/videos.jsonl` provenance.

## Operations Playbook

### Takedown
1. Register a request:
   `python -m aivtuber.cli takedown-register --source-url <url> --reason <msg> --doc-ids X1,X2 --channel @handle`
2. Apply soft/hard removal:
   `python -m aivtuber.cli takedown-apply <request_id> --mode soft --stage clean --stage curated`
3. Generate audit report:
   `python -m aivtuber.cli audit-list --since 0 --out-csv data/policy/audit/report.csv --out-html data/policy/audit/report.html`

### PII Salt Rotation
- Show current salt metadata: `python -m aivtuber.cli pii-show`
- Set a new salt: `python -m aivtuber.cli pii-set-salt <NEW_SALT>`
- Rotate (auto-generate) salt: `python -m aivtuber.cli pii-rotate`

### Storage Lifecycle
- Hash index (dry): `python -m aivtuber.cli storage-scan curated`
- GC (dry/apply): `python -m aivtuber.cli storage-gc curated --older-than 180 --apply`
- Archive snapshot: `python -m aivtuber.cli storage-archive curated`
- Verify archive vs manifest: `python -m aivtuber.cli storage-verify archives/<manifest.json>`
