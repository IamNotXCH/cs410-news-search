"""The ranking functions behind ``rank(candidates, history, method)``.

``popularity``: clicks in the training split.
``profile``: cosine to the dwell-weighted profile of the reading history.
``logreg``: logistic regression over profile cosine, category share and popularity.
``profile_equal`` (evaluation only) is ``profile`` with every click weighted 1.
"""

from __future__ import annotations

from typing import Dict, List, Mapping, Optional, Sequence

from cs410_app.contracts import Article, RankedItem
from cs410_rec.features import FEATURES, candidate_features
from cs410_rec.logreg import LogReg
from cs410_rec.metrics import order
from cs410_rec.popularity import Popularity
from cs410_rec.profile import Vectors, build_profile, category_shares, dot

SCORED_METHODS = ("popularity", "profile", "profile_equal", "logreg")


def _short(title: str, limit: int = 70) -> str:
    return title if len(title) <= limit else title[: limit - 1].rstrip() + "…"


class Recommender:
    def __init__(
        self,
        articles: Mapping[str, Article],
        vectors: Vectors,
        popularity: Popularity,
        model: Optional[LogReg] = None,
    ) -> None:
        self.articles = articles
        self.vectors = vectors
        self.popularity = popularity
        self.model = model
        self.categories = {news_id: article.category for news_id, article in articles.items()}

    def scores(self, candidates: Sequence[str], history: Sequence[dict], method: str) -> List[float]:
        """One score per candidate, in the order of ``candidates``; higher is better."""
        if method == "popularity":
            return [float(self.popularity.count(news_id)) for news_id in candidates]
        if method in ("profile", "profile_equal"):
            profile, _ = build_profile(history, self.vectors, weighted=method == "profile")
            if not profile:  # no usable history: fall back to popularity
                return self.scores(candidates, history, "popularity")
            found = self.vectors(candidates)
            return [dot(profile, found[n]) if n in found else 0.0 for n in candidates]
        if method == "logreg":
            if self.model is None:
                raise ValueError("no logistic regression model is loaded")
            rows = candidate_features(candidates, history, self.vectors, self.categories, self.popularity)
            return [self.model.score(row) for row in rows]
        raise ValueError(f"unknown method {method!r}")

    def rank(self, candidates: Sequence[str], history: Sequence[dict], method: str) -> List[RankedItem]:
        """Every candidate, best first, with a reason grounded in the history."""
        scores = self.scores(candidates, history, method)
        by_id: Dict[str, float] = dict(zip(candidates, scores))
        reasons = self._reasons(candidates, history, method)
        return [RankedItem(n, by_id[n], reasons.get(n)) for n in order(candidates, scores)]

    def _reasons(self, candidates, history, method) -> Dict[str, Optional[str]]:
        profile, used = build_profile(history, self.vectors, weighted=True)
        shares = category_shares(history, self.categories)
        found = self.vectors([n for n, _ in used] + list(candidates)) if profile else {}
        rows = {}
        if method == "logreg" and self.model is not None:
            rows = dict(zip(candidates, candidate_features(
                candidates, history, self.vectors, self.categories, self.popularity)))
        reasons = {}
        for news_id in candidates:
            sentences = {
                "profile_cosine": self._similar(news_id, used, found),
                "category_share": self._category(news_id, shares),
                "popularity": self._popular(news_id),
            }
            if method == "logreg" and news_id in rows:
                terms = self.model.terms(rows[news_id])
                names = [FEATURES[i] for i in sorted(range(len(terms)), key=lambda i: -terms[i]) if terms[i] > 0]
            elif method == "popularity" or not profile:  # popularity ranking or its fallback
                names = ["popularity"]
            else:
                names = ["profile_cosine", "category_share"]
            reasons[news_id] = next((sentences[n] for n in names if sentences[n]), None)
        return reasons

    def _similar(self, news_id, used, found) -> Optional[str]:
        vector = found.get(news_id)
        if not vector:
            return None
        best, best_cosine = None, 0.0
        for history_id, _ in used:
            cosine = dot(vector, found[history_id])
            if cosine > best_cosine:
                best, best_cosine = history_id, cosine
        if best is None:
            return None
        return f'Similar to "{_short(self.articles[best].title)}", which you read'

    def _category(self, news_id, shares) -> Optional[str]:
        category = self.categories.get(news_id)
        share = shares.get(category, 0.0)
        return f"You often read {category} news ({share:.0%} of your history)" if share else None

    def _popular(self, news_id) -> Optional[str]:
        clicks = self.popularity.count(news_id)
        return f"Clicked {clicks} times by other readers" if clicks else None
