"""Small manual evaluation of BM25 and TF-IDF keyword search.

PENS has no search queries, so this uses a handful of written queries
(``queries.jsonl``), each with a one-sentence intent that fixes what counts as
relevant. The top 5 results of both methods are pooled, deduplicated and
shuffled so a judge cannot tell which method found an article, then graded:

    2  mainly about the intent
    1  substantially touches the intent, but it is not the main subject
    0  shares words with the query only, or is about something else

``labels.jsonl`` holds the grades (IDs and numbers only, no article text).
NDCG@5 uses gain 2^grade - 1 and the ideal ordering of every graded article
for that query, so both methods are scored against the same ideal.

Run from the repository root::

    python -m search_eval.evaluate pool --data-dir cs410_data/prepared
    python -m search_eval.evaluate score --data-dir cs410_data/prepared
"""

from __future__ import annotations

import argparse
import json
import math
import random
from pathlib import Path
from typing import Dict, List

from cs410_app.wiring import index_for
from cs410_search.index import NewsIndex

HERE = Path(__file__).resolve().parent
QUERIES = HERE / "queries.jsonl"
LABELS = HERE / "labels.jsonl"
RESULTS = HERE / "results.json"
POOL = HERE.parent / "data" / "search-eval" / "pool.jsonl"  # contains PENS text: not committed
METHODS = ("bm25", "tfidf")
DEPTH = 5
SEED = 410


def read_jsonl(path: Path) -> List[dict]:
    with path.open(encoding="utf-8") as lines:
        return [json.loads(line) for line in lines if line.strip()]


def run_methods(index: NewsIndex, query: str) -> Dict[str, List[str]]:
    return {m: [hit["news_id"] for hit in index.retrieve(query, DEPTH, m)] for m in METHODS}


def make_pool(data_dir: Path) -> None:
    index_path = index_for(data_dir / "articles.jsonl")
    rows = []
    with NewsIndex(index_path) as index:
        for number, q in enumerate(read_jsonl(QUERIES)):
            ranked = run_methods(index, q["query"])
            pooled = sorted({n for ids in ranked.values() for n in ids})
            random.Random(SEED + number).shuffle(pooled)
            for news_id in pooled:
                article = index.article(news_id)
                rows.append({"query": q["query"], "intent": q["intent"], "news_id": news_id,
                             "title": article["title"], "body": article["body"][:900]})
    POOL.parent.mkdir(parents=True, exist_ok=True)
    POOL.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows), encoding="utf-8")
    print(f"{len(rows)} articles to grade for {len(read_jsonl(QUERIES))} queries -> {POOL}")


def dcg(grades: List[int]) -> float:
    return sum((2 ** g - 1) / math.log2(i + 2) for i, g in enumerate(grades))


def score(data_dir: Path) -> None:
    grades: Dict[str, Dict[str, int]] = {}
    for row in read_jsonl(LABELS):
        grades.setdefault(row["query"], {})[row["news_id"]] = int(row["grade"])
    index_path = index_for(data_dir / "articles.jsonl")
    per_query = []
    with NewsIndex(index_path) as index:
        for q in read_jsonl(QUERIES):
            judged = grades.get(q["query"], {})
            ranked = run_methods(index, q["query"])
            missing = {n for ids in ranked.values() for n in ids} - judged.keys()
            if missing:
                raise SystemExit(f"{q['query']!r}: ungraded results {sorted(missing)}; rerun pool")
            ideal = dcg(sorted(judged.values(), reverse=True)[:DEPTH])
            row = {"query": q["query"]}
            for m in METHODS:
                found = [judged[n] for n in ranked[m]]
                row[m] = {
                    "ndcg@5": dcg(found) / ideal if ideal else 0.0,
                    "relevant@5": sum(g > 0 for g in found),
                    "grades": found,
                }
            per_query.append(row)

    mean = {m: {k: sum(r[m][k] for r in per_query) / len(per_query) for k in ("ndcg@5", "relevant@5")}
            for m in METHODS}
    RESULTS.write_text(json.dumps({"mean": mean, "queries": per_query}, indent=2) + "\n", encoding="utf-8")

    print(f"{'query':24} {'BM25':>8} {'TF-IDF':>8}   grades (BM25 | TF-IDF)")
    for r in per_query:
        print(f"{r['query']:24} {r['bm25']['ndcg@5']:8.3f} {r['tfidf']['ndcg@5']:8.3f}   "
              f"{r['bm25']['grades']} | {r['tfidf']['grades']}")
    print(f"{'mean NDCG@5':24} {mean['bm25']['ndcg@5']:8.3f} {mean['tfidf']['ndcg@5']:8.3f}")
    print(f"{'mean relevant in top 5':24} {mean['bm25']['relevant@5']:8.1f} {mean['tfidf']['relevant@5']:8.1f}")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("command", choices=("pool", "score"))
    parser.add_argument("--data-dir", type=Path, default=Path("cs410_data/prepared"))
    args = parser.parse_args()
    (make_pool if args.command == "pool" else score)(args.data_dir)


if __name__ == "__main__":
    main()
