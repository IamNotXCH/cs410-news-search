"""Ranking metrics for one impression with binary click labels."""

from __future__ import annotations

import math
import zlib
from typing import Collection, List, Sequence


def order(candidates: Sequence[str], scores: Sequence[float], salt: str = "") -> List[str]:
    """Candidates by descending score.

    Ties are broken by a fixed hash of ``salt`` and the ID, not by ID order, so
    that methods with many equal scores (an unseen article has popularity 0) are
    neither helped nor hurt by how IDs happen to be assigned.
    """
    keyed = sorted(
        zip(candidates, scores),
        key=lambda item: (-item[1], zlib.crc32(f"{salt}|{item[0]}".encode())),
    )
    return [news_id for news_id, _ in keyed]


def ndcg_at_k(ranked: Sequence[str], clicked: Collection[str], k: int = 10) -> float:
    gain = sum(1.0 / math.log2(i + 2) for i, news_id in enumerate(ranked[:k]) if news_id in clicked)
    ideal = sum(1.0 / math.log2(i + 2) for i in range(min(len(clicked), k)))
    return gain / ideal if ideal else 0.0


def mrr_at_k(ranked: Sequence[str], clicked: Collection[str], k: int = 10) -> float:
    for i, news_id in enumerate(ranked[:k], start=1):
        if news_id in clicked:
            return 1.0 / i
    return 0.0
