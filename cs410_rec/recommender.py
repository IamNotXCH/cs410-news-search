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
from cs410_rec.profile import Vectors, build_profile, category_counts, dot

SCORED_METHODS = ("popularity", "profile", "profile_equal", "logreg")

# A reason is only written when its evidence is strong enough to be worth saying.
SIMILARITY_MIN = 0.10  # cosine to the most similar article the user read
CATEGORY_SHARE_MIN = 0.20  # share of the user's recent clicks in the candidate's category
CATEGORY_READS_MIN = 3  # and at least this many clicks
POPULARITY_CLICKS_MIN = 2  # clicks by other readers in the training split
# "news" is the catch-all category (a third of all articles), so it says nothing about interest.
GENERIC_CATEGORY = "news"
CATEGORY_NAMES = {
    "autos": "Autos", "entertainment": "Entertainment", "finance": "Finance",
    "foodanddrink": "Food & Drink", "health": "Health", "kids": "Kids", "lifestyle": "Lifestyle",
    "movies": "Movies", "music": "Music", "news": "News", "sports": "Sports", "travel": "Travel",
    "tv": "TV", "video": "Video", "weather": "Weather",
}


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
        """One sentence per candidate whose evidence passes the thresholds, else ``None``.

        ``profile`` tries content similarity, then category. ``logreg`` tries only
        the features that pushed the candidate's score up, strongest first, so a
        reason never cites evidence that counted against the article.
        """
        profile, used = build_profile(history, self.vectors, weighted=True)
        counts, total = category_counts(history, self.categories)
        found = self.vectors([n for n, _ in used] + list(candidates)) if profile else {}
        terms = {}
        if method == "logreg" and self.model is not None:
            rows = candidate_features(candidates, history, self.vectors, self.categories, self.popularity)
            terms = {n: self.model.terms(row) for n, row in zip(candidates, rows)}
        reasons = {}
        for news_id in candidates:
            sentences = {
                "profile_cosine": self._similar(news_id, used, found),
                "category_share": self._category(news_id, counts, total),
                "popularity": self._popular(news_id),
            }
            if news_id in terms:
                by_push = sorted(range(len(FEATURES)), key=lambda i: -terms[news_id][i])
                names = [FEATURES[i] for i in by_push if terms[news_id][i] > 0]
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
        if best is None or best_cosine < SIMILARITY_MIN:
            return None
        return f'Similar to "{_short(self.articles[best].title)}", which you read'

    def _category(self, news_id, counts, total) -> Optional[str]:
        category = self.categories.get(news_id)
        reads = counts[category] if category else 0
        if category == GENERIC_CATEGORY or reads < CATEGORY_READS_MIN or reads / total < CATEGORY_SHARE_MIN:
            return None
        name = CATEGORY_NAMES.get(category, category.capitalize())
        if reads == total:
            return f"All {total} of your recent articles were in {name}"
        return f"{reads} of your last {total} articles were in {name}"

    def _popular(self, news_id) -> Optional[str]:
        clicks = self.popularity.count(news_id)
        return f"Clicked {clicks} times by other readers" if clicks >= POPULARITY_CLICKS_MIN else None
