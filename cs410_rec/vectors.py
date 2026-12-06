"""Cache article vectors fetched from the search index."""

from __future__ import annotations

from typing import Callable, Dict, Mapping, Sequence

from cs410_rec.profile import Vector


class CachedVectors:
    """Wrap ``fetch(news_ids) -> {news_id: vector}`` and remember the answers.

    Calling the object returns only articles with a non-empty vector. IDs the
    index does not know, or whose text has no terms, are counted in ``unusable``.
    """

    def __init__(self, fetch: Callable[[Sequence[str]], Mapping[str, Vector]]) -> None:
        self._fetch = fetch
        self._cache: Dict[str, Vector] = {}
        self.unusable: set = set()

    def __call__(self, news_ids: Sequence[str]) -> Dict[str, Vector]:
        missing = [n for n in dict.fromkeys(news_ids) if n not in self._cache]
        if missing:
            found = self._fetch(missing)
            for news_id in missing:
                vector = found.get(news_id) or {}
                self._cache[news_id] = vector
                if not vector:
                    self.unusable.add(news_id)
        return {n: self._cache[n] for n in news_ids if self._cache[n]}
