"""Click counts over the training split."""

from __future__ import annotations

import math
from collections import Counter
from typing import Iterable


class Popularity:
    """How often each article was clicked in the impressions seen so far."""

    def __init__(self) -> None:
        self.clicks: Counter = Counter()
        self.impressions = 0

    @classmethod
    def from_impressions(cls, impressions: Iterable) -> "Popularity":
        popularity = cls()
        for impression in impressions:
            popularity.add(impression.clicked)
        return popularity

    def add(self, clicked: Iterable[str]) -> None:
        self.clicks.update(clicked)
        self.impressions += 1

    def count(self, news_id: str) -> int:
        return self.clicks[news_id]

    def feature(self, news_id: str) -> float:
        """Clicks per 1,000 impressions on a log scale.

        Dividing by the impressions seen keeps the value comparable between
        training rows, which only see earlier impressions, and evaluation
        impressions, which see the whole training split.
        """
        return math.log1p(1000.0 * self.clicks[news_id] / max(self.impressions, 1))
