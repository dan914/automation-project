# Plan (v1.0)
- Goal: ~700M tokens from KR female talk-centric VTubers/streamers (5y horizon).
- Sources: YouTube subtitles + chat; Twitch VOD chat; optional edits/podcasts/community (10–15%).
- Pipeline: catalog → ingest → clean (gate+normalize) → dedup → score (Q) → sample → (qna, meme) → stats.
- Third-party tools, not official APIs.
- Per-channel cap 12%, per-stream chat cap 8% (after sampling).