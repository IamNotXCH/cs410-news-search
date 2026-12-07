"""Placeholder search and ranking for methods that are not connected yet.

Deliberately simple: they only give the page plausible results to display.
Every method answers the same way, and the page labels these results as
placeholders.
"""

from __future__ import annotations

import re
from collections import Counter
from functools import cached_property
from typing import Dict, List, Sequence

from cs410_app.contracts import Article, History, RankedItem, SearchHit

_WORD = re.compile(r"\w+")


def _words(text: str) -> List[str]:
    return _WORD.findall(text.lower())


class Shell:
    def __init__(self, articles: Dict[str, Article]) -> None:
        self._articles = articles

    @cached_property
    def _words(self) -> Dict[str, Counter]:
        # Built on first use: every method is normally connected, so the
        # shell may never be asked to search.
        return {nid: Counter(_words(f"{a.title} {a.body}")) for nid, a in self._articles.items()}

    def retrieve(self, query: str, k: int, method: str) -> List[SearchHit]:
        """Articles containing the query words, most occurrences first."""
        terms = set(_words(query))
        scores = {nid: sum(words[t] for t in terms) for nid, words in self._words.items()}
        hits = sorted((-score, nid) for nid, score in scores.items() if score)
        return [SearchHit(nid, -score) for score, nid in hits[:k]]

    def rank(self, candidates: Sequence[str], history: History, method: str) -> List[RankedItem]:
        """Candidates from the categories the user reads most, first."""
        read = Counter(
            self._articles[e["news_id"]].category for e in history if e["news_id"] in self._articles
        )
        items = []
        for nid in candidates:
            category = self._articles[nid].category
            reason = f"You often read {category} news" if read[category] else None
            items.append(RankedItem(nid, float(read[category]), reason))
        return sorted(items, key=lambda item: -item.score)
