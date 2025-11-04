import re
import unicodedata

URL_RE = re.compile(r"https?://\S+|www\.\S+", re.I)
HANDLE_RE = re.compile(r"@[A-Za-z0-9_]+")
EMOJI_RE = re.compile(r"[\U0001F300-\U0001FAFF]")


def normalize_text(
    text: str,
    *,
    mask_url: bool = False,
    mask_user: bool = False,
    compress: bool = False,
    nfc: bool = True,
) -> str:
    if text is None:
        return ""
    s = text.replace("\uFEFF", "")
    if mask_url or mask_user:
        s = mask_urls_users(s, mask_url=mask_url, mask_user=mask_user)
    if compress:
        s = compress_repetitions(s)
    if nfc:
        s = unicodedata.normalize("NFC", s)
    s = re.sub(r"\s+", " ", s).strip()
    return s


def mask_urls_users(text: str, *, mask_url: bool = True, mask_user: bool = True) -> str:
    s = text
    if mask_url:
        s = URL_RE.sub("<url>", s)
    if mask_user:
        s = HANDLE_RE.sub("<user>", s)
    return s


def _mark_run(match: re.Match, marker: str) -> str:
    run = match.group(0)
    return run[:2] + f"<rep:{marker}>"


def compress_repetitions(text: str) -> str:
    s = re.sub(r"ㅋ{2,}", lambda m: _mark_run(m, "K"), text)
    s = re.sub(r"ㅎ{2,}", lambda m: _mark_run(m, "H"), s)
    s = re.sub(r"[ㅠㅜ]{2,}", lambda m: _mark_run(m, "C"), s)
    s = re.sub(r"([.!?~])\1{2,}", lambda m: _mark_run(m, "PUNCT"), s)
    return s


def emoji_ratio(text: str) -> float:
    if not text:
        return 0.0
    emojis = len(EMOJI_RE.findall(text))
    return emojis / max(1, len(text))


def length_fit_score(text: str, lo: int, hi: int) -> float:
    n = len(text)
    if n <= lo:
        return max(0.0, n / max(1, lo))
    if n >= hi:
        return max(0.0, hi / max(1, n + 1))
    return 1.0
