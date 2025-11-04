from __future__ import annotations

import hashlib
import json
import pathlib
import random
import sqlite3
import time
from typing import Iterable, List

DEFAULT_DB = "data/dedup/index.sqlite"

_PUNCT_TRANSLATION = str.maketrans({c: " " for c in "!?.,;:"})


def _norm_text(s: str) -> str:
    cleaned = (s or "").strip().lower().translate(_PUNCT_TRANSLATION)
    return " ".join(cleaned.split())


def _word_shingles(s: str, n: int = 5) -> List[str]:
    toks = _norm_text(s).split()
    return [" ".join(toks[i : i + n]) for i in range(max(0, len(toks) - n + 1))] or (
        [" ".join(toks)] if toks else []
    )


def _char_shingles(s: str, n: int = 5) -> List[str]:
    s = _norm_text(s)
    return [s[i : i + n] for i in range(max(0, len(s) - n + 1))] or ([s] if s else [])


def _sha1_u32(x: str, salt: str = "") -> int:
    h = hashlib.sha1((salt + "||" + x).encode("utf-8")).digest()
    return int.from_bytes(h[:4], "big", signed=False)


def _sha1_u64(x: str) -> int:
    h = hashlib.sha1(x.encode("utf-8")).digest()
    return int.from_bytes(h[:8], "big", signed=False)


def simhash_64(text: str, n: int = 5) -> int:
    shingles = _char_shingles(text, n=n)
    if not shingles:
        return 0
    bits = [0] * 64
    for sh in shingles:
        hv = _sha1_u64(sh)
        for b in range(64):
            bits[b] += 1 if (hv >> b) & 1 else -1
    out = 0
    for b, v in enumerate(bits):
        if v > 0:
            out |= 1 << b
    return out


def hamming64(a: int, b: int) -> int:
    return (a ^ b).bit_count()


class MinHasher:
    def __init__(self, num_perm: int = 64, seed: int = 2025):
        self.num_perm = num_perm
        rng = random.Random(seed)
        self.salts = [f"S{seed}_{i}_{rng.getrandbits(31)}" for i in range(num_perm)]

    def signature(self, shingles: Iterable[str]) -> list[int]:
        sig = [2**32 - 1] * self.num_perm
        for sh in shingles:
            for i, salt in enumerate(self.salts):
                hv = _sha1_u32(sh, salt=salt)
                if hv < sig[i]:
                    sig[i] = hv
        return sig


def lsh_bands(sig: list[int], bands: int = 8) -> list[str]:
    assert len(sig) % bands == 0
    r = len(sig) // bands
    out = []
    for b in range(bands):
        out.append("|".join(str(x) for x in sig[b * r : (b + 1) * r]))
    return out


def minhash_jaccard(a: list[int], b: list[int]) -> float:
    same = sum(1 for x, y in zip(a, b) if x == y)
    return same / float(len(a) or 1)


class GlobalIndex:
    def __init__(self, db_path: str = DEFAULT_DB, bands: int = 8):
        self.db_path = db_path
        self.bands = bands
        self._hasher = MinHasher()
        pathlib.Path(db_path).parent.mkdir(parents=True, exist_ok=True)
        self._ensure()

    def _ensure(self) -> None:
        with sqlite3.connect(self.db_path) as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS sentences (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    text_hash TEXT NOT NULL,
                    minhash TEXT NOT NULL,
                    simhash TEXT NOT NULL,
                    file TEXT,
                    channel TEXT,
                    ts REAL
                )
                """
            )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS bands (
                    band INTEGER NOT NULL,
                    sig TEXT NOT NULL,
                    sentence_id INTEGER NOT NULL,
                    PRIMARY KEY (band, sig, sentence_id)
                )
                """
            )
            conn.execute("CREATE INDEX IF NOT EXISTS idx_bands ON bands(band, sig)")
            conn.commit()

    def _connect(self) -> sqlite3.Connection:
        return sqlite3.connect(self.db_path)

    def add(self, text: str, file: str = "", channel: str = "", ts: float | None = None) -> int:
        norm = _norm_text(text)
        th = hashlib.sha1(norm.encode("utf-8")).hexdigest()
        mh = self._hasher.signature(_word_shingles(norm, 5))
        sh = simhash_64(norm, 5)
        bands = lsh_bands(mh, self.bands)
        with self._connect() as conn:
            cur = conn.cursor()
            cur.execute(
                "INSERT INTO sentences(text_hash, minhash, simhash, file, channel, ts) VALUES(?,?,?,?,?,?)",
                (th, json.dumps(mh), str(sh), file, channel, ts or time.time()),
            )
            sid = cur.lastrowid
            for i, sig in enumerate(bands):
                cur.execute(
                    "INSERT OR IGNORE INTO bands(band, sig, sentence_id) VALUES(?,?,?)",
                    (i, sig, sid),
                )
            conn.commit()
        return int(sid)

    def candidates(self, text: str) -> list[int]:
        norm = _norm_text(text)
        mh = self._hasher.signature(_word_shingles(norm, 5))
        bands = lsh_bands(mh, self.bands)
        ids: set[int] = set()
        with self._connect() as conn:
            for i, sig in enumerate(bands):
                for row in conn.execute("SELECT sentence_id FROM bands WHERE band=? AND sig=?", (i, sig)):
                    ids.add(row[0])
        return list(ids)

    def fetch(self, sid: int) -> tuple[list[int], int]:
        with self._connect() as conn:
            cur = conn.execute(
                "SELECT minhash, simhash FROM sentences WHERE id=?",
                (sid,),
            )
            row = cur.fetchone()
            if not row:
                return [], 0
            return json.loads(row[0]), int(row[1])

    def is_duplicate(self, text: str, jaccard_thr: float = 0.9, simhash_thr: float = 0.85) -> bool:
        norm = _norm_text(text)
        mh_new = self._hasher.signature(_word_shingles(norm, 5))
        sh_new = simhash_64(norm, 5)
        for sid in self.candidates(text):
            mh_old, sh_old = self.fetch(sid)
            if not mh_old:
                continue
            jac = minhash_jaccard(mh_new, mh_old)
            if jac >= jaccard_thr:
                return True
            sim = 1.0 - (hamming64(sh_new, sh_old) / 64.0)
            if sim >= simhash_thr:
                return True
        return False
