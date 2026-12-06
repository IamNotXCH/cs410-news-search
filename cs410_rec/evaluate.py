"""Offline evaluation of the ranking methods on one prepared split.

Every method ranks the full candidate list of each impression; NDCG@k and
MRR@k are computed per impression and then averaged. Popularity counts come
from the training split only.
"""

from __future__ import annotations

import argparse
import json
import math
from pathlib import Path
from typing import Callable, Dict, List, Sequence

from cs410_app.data import load_articles
from cs410_rec.data import Impression, load_popularity, load_split
from cs410_rec.logreg import LogReg
from cs410_rec.metrics import mrr_at_k, ndcg_at_k, order
from cs410_rec.recommender import Recommender
from cs410_rec.vectors import CachedVectors
from cs410_search.index import NewsIndex

ScoreFn = Callable[[Impression], Sequence[float]]


def per_impression(
    impressions: Sequence[Impression], score: ScoreFn, k: int = 10
) -> Dict[str, List[float]]:
    ndcg, mrr = [], []
    for impression in impressions:
        ranked = order(impression.candidates, score(impression), impression.impression_id)
        ndcg.append(ndcg_at_k(ranked, impression.clicked, k))
        mrr.append(mrr_at_k(ranked, impression.clicked, k))
    return {"ndcg": ndcg, "mrr": mrr}


def mean(values: Sequence[float]) -> float:
    return sum(values) / len(values) if values else 0.0


def paired_difference(a: Sequence[float], b: Sequence[float]) -> Dict[str, float]:
    """Mean of ``a - b`` over impressions and its standard error."""
    diffs = [x - y for x, y in zip(a, b)]
    n = len(diffs)
    center = mean(diffs)
    variance = sum((d - center) ** 2 for d in diffs) / (n - 1) if n > 1 else 0.0
    return {"mean": center, "stderr": math.sqrt(variance / n) if n else 0.0}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data-dir", required=True, type=Path, help="prepared data directory")
    parser.add_argument("--index", required=True, type=Path, help="index built by cs410_search.index")
    parser.add_argument("--split", choices=("train", "tune", "test"), default="tune")
    parser.add_argument("--model", type=Path, help="logistic regression file from cs410_rec.train")
    parser.add_argument("--k", type=int, default=10)
    parser.add_argument("--out", type=Path, help="write the results as JSON")
    args = parser.parse_args()

    articles = load_articles(args.data_dir)
    impressions = load_split(args.data_dir, args.split)
    popularity = load_popularity(args.data_dir)
    with NewsIndex(args.index) as index:
        vectors = CachedVectors(index.article_vectors)
        model = LogReg.load(args.model) if args.model else None
        recommender = Recommender(articles, vectors, popularity, model)
        methods = ["popularity", "profile_equal", "profile"] + (["logreg"] if model else [])
        # Equal scores everywhere, so the order is the hash tie-break: a random reference.
        results = {"random": per_impression(impressions, lambda i: [0.0] * len(i.candidates), args.k)}
        results.update({
            method: per_impression(
                impressions, lambda i, m=method: recommender.scores(i.candidates, i.history, m), args.k
            )
            for method in methods
        })
        unusable = len(vectors.unusable)

    summary = {
        "split": args.split,
        "k": args.k,
        "impressions": len(impressions),
        "candidates": sum(len(i.candidates) for i in impressions),
        "clicks": sum(len(i.clicked) for i in impressions),
        "empty_history_impressions": sum(1 for i in impressions if not i.history),
        "articles_without_vector": unusable,
        "train_impressions_for_popularity": popularity.impressions,
        "metrics": {m: {"ndcg": mean(r["ndcg"]), "mrr": mean(r["mrr"])} for m, r in results.items()},
        "dwell_weighted_minus_equal": {
            name: paired_difference(results["profile"][name], results["profile_equal"][name])
            for name in ("ndcg", "mrr")
        },
    }
    if model:
        summary["logreg_minus_profile"] = {
            name: paired_difference(results["logreg"][name], results["profile"][name])
            for name in ("ndcg", "mrr")
        }
    print(f"{args.split}: {summary['impressions']} impressions, {summary['candidates']} candidates, "
          f"{summary['clicks']} clicks, {summary['empty_history_impressions']} with empty history, "
          f"{unusable} articles without a vector")
    print(f"{'method':<16}{'NDCG@' + str(args.k):>10}{'MRR@' + str(args.k):>10}")
    for method, row in summary["metrics"].items():
        print(f"{method:<16}{row['ndcg']:>10.4f}{row['mrr']:>10.4f}")
    for key, label in (("dwell_weighted_minus_equal", "dwell-weighted minus equal-weight"),
                       ("logreg_minus_profile", "logreg minus profile")):
        for name, row in summary.get(key, {}).items():
            print(f"{label} {name}: {row['mean']:+.4f} (stderr {row['stderr']:.4f})")
    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
