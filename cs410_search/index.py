"""Build and query a local SQLite index over prepared PENS articles."""

import argparse
from collections import Counter, defaultdict
from contextlib import closing
import json
import math
import os
from pathlib import Path
import re
import sqlite3
import tempfile
import zlib


TOKENS = re.compile(r"[^\W_]+")
TITLE_WEIGHT = 2.0
MAX_QUERY_TERMS = 32


def tokenize(text):
    return TOKENS.findall(text.casefold())


def term_weight(count, idf):
    return (1 + math.log(count)) * idf


def build_index(articles_path, index_path):
    """Index JSONL articles and return the number indexed."""
    index_path = Path(index_path)
    if index_path.exists():
        raise FileExistsError(index_path)
    index_path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=index_path.parent) as temp:
        database = Path(temp) / "index.sqlite"
        with closing(sqlite3.connect(database)) as db, db:
            db.executescript("""
                CREATE TABLE articles (
                    id INTEGER PRIMARY KEY, news_id TEXT NOT NULL UNIQUE,
                    title TEXT NOT NULL, body TEXT NOT NULL,
                    category TEXT NOT NULL, topic TEXT NOT NULL,
                    counts BLOB NOT NULL, norm REAL NOT NULL DEFAULT 0
                );
                CREATE VIRTUAL TABLE search USING fts5(
                    title, body, content='', tokenize='unicode61 remove_diacritics 0'
                );
                CREATE VIRTUAL TABLE postings USING fts5vocab(search, 'instance');
                CREATE TABLE weights (term TEXT PRIMARY KEY, idf REAL NOT NULL);
            """)
            size = 0
            frequencies = Counter()
            with Path(articles_path).open(encoding="utf-8") as source:
                for line in source:
                    row = json.loads(line)
                    title = tokenize(row["title"])
                    body = tokenize(row["body"])
                    counts = Counter(title + body)
                    frequencies.update(counts.keys())
                    packed = zlib.compress(json.dumps(counts, ensure_ascii=False).encode())
                    size += 1
                    db.execute("INSERT INTO articles VALUES (?, ?, ?, ?, ?, ?, ?, 0)", (
                        size, row["news_id"], row["title"], row["body"],
                        row["category"], row["topic"], packed,
                    ))
                    db.execute("INSERT INTO search(rowid, title, body) VALUES (?, ?, ?)", (
                        size, " ".join(title), " ".join(body),
                    ))
            if not size:
                raise ValueError("The article file contains no records")
            idf = {term: math.log((size + 1) / (df + 1)) + 1
                   for term, df in frequencies.items()}
            db.executemany("INSERT INTO weights VALUES (?, ?)", idf.items())
            rows = db.execute("SELECT id, counts FROM articles")
            while batch := rows.fetchmany(256):
                norms = []
                for identifier, packed in batch:
                    counts = json.loads(zlib.decompress(packed))
                    norm = math.sqrt(sum(term_weight(count, idf[term]) ** 2
                                         for term, count in counts.items()))
                    norms.append((norm, identifier))
                db.executemany("UPDATE articles SET norm = ? WHERE id = ?", norms)
            db.execute("INSERT INTO search(search) VALUES ('optimize')")
        if index_path.exists():
            raise FileExistsError(index_path)
        os.rename(database, index_path)
    return size


class NewsIndex:
    """Read-only retrieval interface for the UI and ranking module."""

    def __init__(self, path):
        uri = Path(path).resolve().as_uri() + "?mode=ro"
        self.db = sqlite3.connect(uri, uri=True)
        self.db.row_factory = sqlite3.Row
        self._idf = None

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.db.close()

    def retrieve(self, query, k=10, method="bm25"):
        """Return ranked dictionaries with news_id and score (higher is better)."""
        if method not in {"bm25", "tfidf"}:
            raise ValueError("method must be bm25 or tfidf")
        if k < 0:
            raise ValueError("k must be nonnegative")
        counts = Counter(tokenize(query[:4096]))
        counts = {term: counts[term] for term in list(counts)[:MAX_QUERY_TERMS]}
        if not counts or not k:
            return []
        if method == "bm25":
            # Terms contain only letters/numbers. OR allows partial query matches.
            expression = " OR ".join(f'"{term}"' for term in counts)
            rows = self.db.execute("""
                SELECT a.news_id, -bm25(search, ?, 1.0) AS score
                FROM search JOIN articles a ON a.id = search.rowid
                WHERE search MATCH ? ORDER BY score DESC, a.news_id LIMIT ?
            """, (TITLE_WEIGHT, expression, k))
            return [dict(row) for row in rows]
        return self._tfidf(counts, k)

    def _tfidf(self, counts, k):
        scores = defaultdict(float)
        query_norm_squared = 0.0
        for term, count in counts.items():
            row = self.db.execute("SELECT idf FROM weights WHERE term = ?", (term,)).fetchone()
            if row is None:
                continue
            idf = row["idf"]
            weight = term_weight(count, idf)
            query_norm_squared += weight ** 2
            rows = self.db.execute("""
                SELECT a.news_id, a.norm, COUNT(*) AS frequency
                FROM postings p JOIN articles a ON a.id = p.doc
                WHERE p.term = ? GROUP BY p.doc
            """, (term,))
            for article in rows:
                scores[article["news_id"]] += (
                    weight * term_weight(article["frequency"], idf) / article["norm"]
                )
        if not scores:
            return []
        norm = math.sqrt(query_norm_squared)
        return [{"news_id": news_id, "score": score / norm} for news_id, score in
                sorted(scores.items(), key=lambda item: (-item[1], item[0]))[:k]]

    def article_vectors(self, news_ids):
        """Return unit TF-IDF vectors as {news_id: {term: weight}} for found IDs."""
        if not news_ids:
            return {}
        if self._idf is None:
            self._idf = dict(self.db.execute("SELECT term, idf FROM weights"))
        vectors = {}
        for news_id in dict.fromkeys(news_ids):
            row = self.db.execute("SELECT counts, norm FROM articles WHERE news_id = ?", (news_id,)).fetchone()
            if row is not None:
                counts = json.loads(zlib.decompress(row["counts"]))
                vectors[news_id] = {
                    term: term_weight(count, self._idf[term]) / row["norm"]
                    for term, count in counts.items()
                }
        return vectors

    def article(self, news_id):
        """Return article metadata and original text, or None for a missing ID."""
        row = self.db.execute("""
            SELECT news_id, title, body, category, topic FROM articles WHERE news_id = ?
        """, (news_id,)).fetchone()
        return dict(row) if row is not None else None


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    build = commands.add_parser("build")
    build.add_argument("--articles", required=True, type=Path)
    build.add_argument("--index", required=True, type=Path)
    search = commands.add_parser("search")
    search.add_argument("--index", required=True, type=Path)
    search.add_argument("--query", required=True)
    search.add_argument("--method", choices=("bm25", "tfidf"), default="bm25")
    search.add_argument("--top-k", type=int, default=5)
    args = parser.parse_args()
    if args.command == "build":
        print(f"Indexed {build_index(args.articles, args.index):,} articles")
    else:
        with NewsIndex(args.index) as index:
            for result in index.retrieve(args.query, args.top_k, args.method):
                title = index.article(result["news_id"])["title"]
                print(f"{result['score']:.6f}\t{result['news_id']}\t{title}")


if __name__ == "__main__":
    main()
