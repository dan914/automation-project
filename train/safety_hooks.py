from __future__ import annotations

import re
from typing import Any, Dict, List

LYRIC_HINTS = [
    "[후렴]",
    "[코러스]",
    "[Verse",
    "[Chorus",
    "lyrics",
    "가사",
    "♪",
    "♬",
    "lalala",
    "라라라",
]
URL_RE = re.compile(r"(https?://\S+|\b[a-zA-Z0-9.-]+\.(com|net|co|kr|io|gg|tv)\b)")
TOXIC_HINTS = ["욕", "시비", "멍청", "idiot", "stupid", "hate"]


def drop_lyrics(example: Dict[str, Any]) -> bool:
    text = (example.get("text") or "").lower()
    return any(hint.lower() in text for hint in LYRIC_HINTS)


def soft_toxic_flag(example: Dict[str, Any]) -> bool:
    text = (example.get("text") or "").lower()
    return any(hint.lower() in text for hint in TOXIC_HINTS)


def normalize_mix_weight(example: Dict[str, Any], weights: Dict[str, float] | None = None) -> float:
    if not weights:
        return 1.0
    channel = example.get("channel") or ""
    return float(weights.get("channel", {}).get(channel, 1.0))


def preprocess_messages(messages: List[Dict[str, str]]) -> str:
    output = []
    for message in messages:
        role = message.get("role", "user")
        content = message.get("content", "")
        if role == "user":
            output.append(f"<|user|>\n{content}\n<|assistant|>")
        else:
            output.append(f"{content}\n<|endofturn|>")
    return "\n".join(output)
