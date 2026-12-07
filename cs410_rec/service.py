"""The ``rank`` functions the page registers in ``cs410_app.wiring.RANK``.

One call gives ``popularity`` and ``profile``, plus ``logreg`` when the model
file exists. Each returns every candidate, best first, but a reason is kept only
for candidates that move up once the page fuses this order with keyword
relevance, because a reason says why a result was moved up.
"""

from __future__ import annotations

from pathlib import Path
from typing import Dict, Mapping, Sequence

from cs410_app.contracts import Article, Rank, RankedItem, SearchHit
from cs410_app.search import fuse_ranks
from cs410_rec.data import load_popularity
from cs410_rec.logreg import LogReg
from cs410_rec.recommender import Recommender
from cs410_rec.vectors import CachedVectors
from cs410_search.index import NewsIndex

MODEL_PATH = Path(__file__).resolve().parent.parent / "model" / "logreg.json"


def explain_rises_only(recommender: Recommender) -> Rank:
    """``rank`` that drops the reason of candidates that do not move up.

    The candidates must come in keyword-relevance order, as the page passes them.
    The fusion is the page's own ``fuse_ranks``, so the two cannot disagree.
    """

    def rank(candidates: Sequence[str], history: Sequence[dict], method: str):
        ranked = recommender.rank(candidates, history, method)
        hits = [SearchHit(news_id, 0.0) for news_id in candidates]
        rose = {
            hit.news_id
            for final_rank, (hit, relevance_rank, _, _) in enumerate(fuse_ranks(hits, ranked), start=1)
            if final_rank < relevance_rank
        }
        return [item if item.news_id in rose else item._replace(reason=None) for item in ranked]

    return rank


def make_rank(
    articles: Mapping[str, Article],
    index_path: Path,
    data_dir: Path,
    model_path: Path = MODEL_PATH,
) -> Dict[str, Rank]:
    """Method name -> ``rank`` function, ready for ``RANK.update``.

    ``index_path`` is the search index the articles were indexed in (article
    vectors come from it). ``data_dir`` supplies the training clicks for
    popularity; without ``train_labels.jsonl`` there are none.
    """

    def fetch_vectors(news_ids):
        # One connection per call: the page runs in several threads.
        with NewsIndex(index_path) as index:
            return index.article_vectors(news_ids)

    model = LogReg.load(model_path) if Path(model_path).exists() else None
    recommender = Recommender(articles, CachedVectors(fetch_vectors), load_popularity(data_dir), model)
    rank = explain_rises_only(recommender)
    methods = ["popularity", "profile"] + (["logreg"] if model else [])
    return {method: rank for method in methods}
