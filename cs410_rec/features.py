"""Feature rows for the logistic regression: one row per candidate."""

from __future__ import annotations

from typing import Iterable, List, Mapping, Sequence, Tuple

from cs410_rec.data import Impression
from cs410_rec.popularity import Popularity
from cs410_rec.profile import Vectors, build_profile, category_shares, dot

FEATURES = ("profile_cosine", "category_share", "popularity")


def candidate_features(
    candidates: Sequence[str],
    history: Sequence[dict],
    vectors: Vectors,
    categories: Mapping[str, str],
    popularity: Popularity,
) -> List[Tuple[float, float, float]]:
    """Features of each candidate for one user, in the order of ``candidates``.

    Only the history is used, never the outcome of the impression. The profile
    is dwell-weighted; with no usable history the first two features are 0.
    """
    profile, _ = build_profile(history, vectors, weighted=True)
    shares = category_shares(history, categories)
    candidate_vectors = vectors(candidates) if profile else {}
    rows = []
    for news_id in candidates:
        vector = candidate_vectors.get(news_id)
        rows.append((
            dot(profile, vector) if vector else 0.0,
            shares.get(categories.get(news_id), 0.0),
            popularity.feature(news_id),
        ))
    return rows


def training_rows(
    impressions: Sequence[Impression], vectors: Vectors, categories: Mapping[str, str]
) -> Tuple[List[Tuple[float, float, float]], List[int], Popularity]:
    """Rows and click labels for training, plus the popularity of the whole split.

    Impressions must be in time order. A row's popularity counts only
    impressions with an earlier time, so an impression never sees its own clicks
    or later ones.
    """
    popularity = Popularity()
    rows: list = []
    labels: List[int] = []
    start = 0
    while start < len(impressions):
        end = start
        while end < len(impressions) and impressions[end].impression_time == impressions[start].impression_time:
            end += 1
        group = impressions[start:end]
        for impression in group:
            rows.extend(candidate_features(
                impression.candidates, impression.history, vectors, categories, popularity
            ))
            labels.extend(int(news_id in impression.clicked) for news_id in impression.candidates)
        for impression in group:
            popularity.add(impression.clicked)
        start = end
    return rows, labels, popularity


def impression_rows(
    impressions: Iterable[Impression],
    vectors: Vectors,
    categories: Mapping[str, str],
    popularity: Popularity,
) -> dict:
    """Feature rows of each impression by ID, using fixed popularity statistics."""
    return {
        impression.impression_id: candidate_features(
            impression.candidates, impression.history, vectors, categories, popularity
        )
        for impression in impressions
    }
