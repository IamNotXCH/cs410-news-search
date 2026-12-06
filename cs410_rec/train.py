"""Fit the logistic regression on the training split and pick the penalty on tune.

The model is fitted on training impressions only. Each candidate is one row
(clicked = 1); its popularity feature counts only earlier training impressions.
Each penalty is scored by NDCG@10 on the tune split, using popularity from the
whole training split, and the best one is saved. The test split is not touched.
"""

from __future__ import annotations

import argparse
from pathlib import Path

from cs410_app.data import load_articles
from cs410_rec.data import load_split
from cs410_rec.evaluate import mean, per_impression
from cs410_rec.features import FEATURES, impression_rows, training_rows
from cs410_rec.logreg import fit
from cs410_rec.vectors import CachedVectors
from cs410_search.index import NewsIndex

DEFAULT_L2 = (0.1, 1.0, 10.0, 100.0, 1000.0, 10000.0)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data-dir", required=True, type=Path, help="prepared data directory")
    parser.add_argument("--index", required=True, type=Path, help="index built by cs410_search.index")
    parser.add_argument("--out", type=Path, default=Path("model/logreg.json"))
    parser.add_argument("--l2", type=float, nargs="+", default=list(DEFAULT_L2))
    parser.add_argument("--k", type=int, default=10)
    args = parser.parse_args()
    if args.out.exists():
        parser.error("output file already exists; choose a new path")

    articles = load_articles(args.data_dir)
    categories = {news_id: article.category for news_id, article in articles.items()}
    train = load_split(args.data_dir, "train")
    tune = load_split(args.data_dir, "tune")
    with NewsIndex(args.index) as index:
        vectors = CachedVectors(index.article_vectors)
        rows, labels, popularity = training_rows(train, vectors, categories)
        tune_rows = impression_rows(tune, vectors, categories, popularity)
    print(f"train: {len(train)} impressions, {len(rows)} rows, {sum(labels)} clicked; "
          f"tune: {len(tune)} impressions; {len(vectors.unusable)} articles without a vector", flush=True)

    best = None
    tried = {}
    for l2 in args.l2:
        model = fit(rows, labels, FEATURES, l2)
        ndcg = mean(per_impression(
            tune, lambda i: [model.score(row) for row in tune_rows[i.impression_id]], args.k
        )["ndcg"])
        tried[l2] = ndcg
        print(f"l2={l2:g}: tune NDCG@{args.k} {ndcg:.4f}  weights "
              + ", ".join(f"{n}={w:+.3f}" for n, w in zip(FEATURES, model.weights)), flush=True)
        if best is None or ndcg > best[0]:
            best = (ndcg, model)
    ndcg, model = best
    model.save(
        args.out,
        train_impressions=len(train), train_rows=len(rows), train_clicks=sum(labels),
        tune_impressions=len(tune), tune_ndcg_by_l2={str(k): v for k, v in tried.items()},
    )
    print(f"saved l2={model.l2:g} (tune NDCG@{args.k} {ndcg:.4f}) to {args.out}")


if __name__ == "__main__":
    main()
