from __future__ import annotations

import re

EMOJI_RE = re.compile(
    "["
    "\U0001F300-\U0001F5FF"
    "\U0001F600-\U0001F64F"
    "\U0001F680-\U0001F6FF"
    "\U0001F700-\U0001F77F"
    "\U0001F780-\U0001F7FF"
    "\U0001F800-\U0001F8FF"
    "\U0001F900-\U0001F9FF"
    "\U0001FA00-\U0001FA6F"
    "\U0001FA70-\U0001FAFF"
    "\u2600-\u26FF"
    "\u2700-\u27BF"
    "]",
    flags=re.UNICODE,
)

URL_RE = re.compile(r"(https?://\S+|\b[a-zA-Z0-9.-]+\.(com|net|co|kr|io|gg|tv)\b)")
REPEAT_CHAR_RE = re.compile(r"(.)\1{2,}")
AD_WORDS = [
    "광고",
    "할인",
    "쿠폰",
    "이벤트",
    "스폰",
    "협찬",
    "sponsored",
    "sponsor",
    "AD",
    "광고주",
    "구매",
    "링크",
    "최저가",
    "무료",
    "체험단",
    "홍보",
]


def emoji_ratio(text: str) -> float:
    if not text:
        return 0.0
    emojis = EMOJI_RE.findall(text)
    return min(1.0, len("".join(emojis)) / max(1, len(text)))


def url_density(text: str) -> float:
    if not text:
        return 0.0
    hits = URL_RE.findall(text)
    length = 0
    for hit in hits:
        length += len(hit[0] if isinstance(hit, tuple) else hit)
    return min(1.0, length / max(1, len(text)))


def repetition_ratio(text: str) -> float:
    if not text:
        return 0.0
    repeats = REPEAT_CHAR_RE.findall(text)
    return min(1.0, sum(len(rep) for rep in repeats) / max(1, len(text)))


def ad_keyword_score(text: str) -> float:
    if not text:
        return 0.0
    lowered = text.lower()
    hits = sum(1 for word in AD_WORDS if word.lower() in lowered)
    return min(1.0, hits / 3.0)


def spam_score(text: str) -> float:
    emoji = emoji_ratio(text)
    url = url_density(text)
    repeat = repetition_ratio(text)
    ad = ad_keyword_score(text)
    return max(0.0, min(1.0, 0.35 * emoji + 0.30 * url + 0.20 * repeat + 0.15 * ad))
