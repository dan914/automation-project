"""Heuristics and reports for QA sampling."""

from .heuristics import (
    AD_WORDS,
    EMOJI_RE,
    URL_RE,
    ad_keyword_score,
    emoji_ratio,
    repetition_ratio,
    spam_score,
    url_density,
)
from .review import lyrics_scan, scan_flags

__all__ = [
    "AD_WORDS",
    "EMOJI_RE",
    "URL_RE",
    "ad_keyword_score",
    "emoji_ratio",
    "repetition_ratio",
    "spam_score",
    "url_density",
    "lyrics_scan",
    "scan_flags",
]
