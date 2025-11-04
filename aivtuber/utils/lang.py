from __future__ import annotations
from dataclasses import dataclass
try:
    from pycld3 import NNetLanguageIdentifier
except Exception:  # pragma: no cover
    NNetLanguageIdentifier = None

@dataclass
class LangResult:
    lang: str
    prob: float

_detector = None

def _get_detector():
    global _detector
    if _detector is None and NNetLanguageIdentifier is not None:
        _detector = NNetLanguageIdentifier(0, 512)
    return _detector

def detect_ko_prob(text: str) -> LangResult:
    det = _get_detector()
    if not det:
        # Fallback heuristic: assume Korean if contains Hangul
        import re
        has_kr = bool(re.search(r"[\uac00-\ud7a3]", text))
        return LangResult("ko" if has_kr else "other", 0.9 if has_kr else 0.1)
    res = det.FindLanguage(text)
    return LangResult(res.language, res.probability)