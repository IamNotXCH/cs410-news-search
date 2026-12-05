"""Search with optional personalization: the entry point the web page calls.

Personalized ordering merges two rankings of the same retrieved articles. The
text relevance rank (from ``retrieve``) and the recommendation rank (from
``rank``) are combined with a fixed weight that favors query relevance, so
personalization reorders results without overriding what the user searched for.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, List, Optional, Tuple

from cs410_app.contracts import (
    Article,
    History,
    Rank,
    RankedItem,
    RecMethod,
    Retrieve,
    SearchHit,
    SearchMethod,
)

RELEVANCE_WEIGHT = 0.7


@dataclass(frozen=True)
class Result:
    article: Article
    rank: int
    relevance_score: float
    relevance_rank: int
    # Set only when personalization was applied.
    rec_score: Optional[float] = None
    rec_rank: Optional[int] = None
    reason: Optional[str] = None

    @property
    def moved(self) -> int:
        """Places gained (positive) or lost (negative) versus relevance order."""
        return self.relevance_rank - self.rank


@dataclass(frozen=True)
class SearchResponse:
    results: List[Result]
    personalized: bool
    # Why personalization was requested but not applied, if it was not.
    notice: Optional[str] = None


def fuse_ranks(
    hits: List[SearchHit],
    ranked: List[RankedItem],
    relevance_weight: float = RELEVANCE_WEIGHT,
) -> List[Tuple[SearchHit, int, Optional[RankedItem], int]]:
    """Order hits by a weighted sum of relevance rank and recommendation rank.

    Returns ``(hit, relevance_rank, ranked_item, rec_rank)`` in final order.
    Ranks are 1-based. Hits the recommender did not return rank last on the
    recommendation side; ties fall back to relevance order.
    """
    rec_by_id = {item.news_id: (i, item) for i, item in enumerate(ranked, start=1)}
    missing_rank = len(ranked) + 1
    rows = []
    for rel_rank, hit in enumerate(hits, start=1):
        rec_rank, item = rec_by_id.get(hit.news_id, (missing_rank, None))
        combined = relevance_weight * rel_rank + (1 - relevance_weight) * rec_rank
        rows.append((combined, rel_rank, hit, item, rec_rank))
    rows.sort(key=lambda row: (row[0], row[1]))
    return [(hit, rel_rank, item, rec_rank) for _, rel_rank, hit, item, rec_rank in rows]


def search(
    query: str,
    *,
    retrieve: Retrieve,
    rank: Rank,
    articles: Dict[str, Article],
    k: int = 10,
    search_method: SearchMethod = "bm25",
    history: Optional[History] = None,
    personalize: bool = False,
    rec_method: RecMethod = "profile",
) -> SearchResponse:
    hits = [SearchHit(*hit) for hit in retrieve(query, k, search_method)]
    hits = [hit for hit in hits if hit.news_id in articles]

    notice = None
    if personalize and not history:
        notice = "This user has no reading history, so results use keyword relevance only."
    if not personalize or not history or not hits:
        return SearchResponse(
            results=[
                Result(articles[hit.news_id], i, hit.score, i) for i, hit in enumerate(hits, start=1)
            ],
            personalized=False,
            notice=notice,
        )

    ranked = [RankedItem(*item) for item in rank([hit.news_id for hit in hits], history, rec_method)]
    results = [
        Result(
            article=articles[hit.news_id],
            rank=final_rank,
            relevance_score=hit.score,
            relevance_rank=rel_rank,
            rec_score=item.score if item else None,
            rec_rank=rec_rank,
            reason=item.reason if item else None,
        )
        for final_rank, (hit, rel_rank, item, rec_rank) in enumerate(fuse_ranks(hits, ranked), start=1)
    ]
    return SearchResponse(results=results, personalized=True)
