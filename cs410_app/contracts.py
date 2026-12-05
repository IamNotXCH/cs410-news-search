"""Interfaces between retrieval (A), recommendation (B) and the web page (C).

Data follows the output of ``cs410_data/prepare_pens.py``:

- an article is a row of ``articles.jsonl``;
- a reading history is the ``history`` list of a ``*_inputs.jsonl`` row, i.e.
  dicts with ``news_id``, ``dwell_seconds`` (may be ``None``) and
  ``exposure_time``.

The page calls two functions:

- ``retrieve(query, k, method)`` with ``method`` in ``{"bm25", "tfidf"}``,
  returning up to ``k`` ``(news_id, score)`` pairs, best first;
- ``rank(candidates, history, method)`` with ``method`` in
  ``{"popularity", "profile", "logreg"}``, returning every candidate as
  ``(news_id, score, reason)``, best first. ``reason`` is a short sentence
  shown under the result, or ``None``.

Plain tuples are fine; the page wraps them in the named tuples below.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Callable, Literal, NamedTuple, Optional, Sequence

SearchMethod = Literal["bm25", "tfidf"]
RecMethod = Literal["popularity", "profile", "logreg"]

SEARCH_METHODS: tuple = ("bm25", "tfidf")
REC_METHODS: tuple = ("profile", "logreg", "popularity")

History = Sequence[dict]


@dataclass(frozen=True)
class Article:
    news_id: str
    title: str
    body: str
    category: str
    topic: str


class SearchHit(NamedTuple):
    news_id: str
    score: float


class RankedItem(NamedTuple):
    news_id: str
    score: float
    reason: Optional[str] = None


Retrieve = Callable[[str, int, SearchMethod], Sequence[Any]]
Rank = Callable[[Sequence[str], History, RecMethod], Sequence[Any]]
