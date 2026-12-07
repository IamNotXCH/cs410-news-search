"""User interest profile from reading history.

Article vectors are sparse ``{term: weight}`` dicts of unit length, as returned
by ``NewsIndex.article_vectors``. A history event is a dict with ``news_id`` and
``dwell_seconds`` (``None`` when unknown).
"""

from __future__ import annotations

import math
from collections import Counter
from typing import Callable, Dict, List, Mapping, Sequence, Tuple

Vector = Dict[str, float]
# Maps article IDs to their vectors; unknown articles are left out.
Vectors = Callable[[Sequence[str]], Mapping[str, Vector]]

DWELL_CAP_SECONDS = 180.0
HISTORY_LIMIT = 30


def dwell_weight(seconds, cap: float = DWELL_CAP_SECONDS) -> float:
    """1 for unknown or invalid dwell time, rising to 2 at ``cap`` seconds."""
    if seconds is None or isinstance(seconds, bool) or not 0 <= seconds < math.inf:
        return 1.0
    return 1.0 + math.log1p(min(seconds, cap)) / math.log1p(cap)


def dot(a: Vector, b: Vector) -> float:
    if len(a) > len(b):
        a, b = b, a
    return sum(weight * b.get(term, 0.0) for term, weight in a.items())


def build_profile(
    history: Sequence[dict], vectors: Vectors, weighted: bool = True, limit: int = HISTORY_LIMIT
) -> Tuple[Vector, List[Tuple[str, float]]]:
    """Unit-length weighted mean of the latest clicked articles.

    Returns the profile (empty when no history article has a vector) and the
    ``(news_id, weight)`` pairs that went into it. ``weighted=False`` gives every
    click weight 1.
    """
    events = list(history)[-limit:]
    found = vectors([event["news_id"] for event in events])
    total: Vector = {}
    used = []
    for event in events:
        vector = found.get(event["news_id"])
        if not vector:
            continue
        weight = dwell_weight(event.get("dwell_seconds")) if weighted else 1.0
        for term, value in vector.items():
            total[term] = total.get(term, 0.0) + weight * value
        used.append((event["news_id"], weight))
    norm = math.sqrt(sum(value * value for value in total.values()))
    if not norm:
        return {}, []
    return {term: value / norm for term, value in total.items()}, used


def category_shares(
    history: Sequence[dict], categories: Mapping[str, str], limit: int = HISTORY_LIMIT
) -> Dict[str, float]:
    """Dwell-weighted share of each category among the latest clicks."""
    totals: Dict[str, float] = {}
    for event in list(history)[-limit:]:
        category = categories.get(event["news_id"])
        if category is not None:
            totals[category] = totals.get(category, 0.0) + dwell_weight(event.get("dwell_seconds"))
    whole = sum(totals.values())
    return {category: weight / whole for category, weight in totals.items()} if whole else {}


def category_counts(
    history: Sequence[dict], categories: Mapping[str, str], limit: int = HISTORY_LIMIT
) -> Tuple[Counter, int]:
    """Number of latest clicks in each category, and how many clicks were counted."""
    counts = Counter(
        categories[event["news_id"]] for event in list(history)[-limit:] if event["news_id"] in categories
    )
    return counts, sum(counts.values())
