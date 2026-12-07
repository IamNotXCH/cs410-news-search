"""Connect the page to data, search and recommendation.

Search uses an index built from the selected article collection, and
recommendation uses the project's ranking methods on that same index.
Entries in ``SEARCH`` or ``RANK`` replace a built-in method, which is useful
in tests; methods with neither fall back to the placeholder shell, and the page
marks them as not connected.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Dict, List

from cs410_app.contracts import REC_METHODS, Article, Rank, Retrieve
from cs410_app.data import DEMO_DATA_DIR, DemoUser, load_articles, load_demo_users
from cs410_app.shell import Shell
from cs410_rec.data import load_popularity
from cs410_rec.logreg import LogReg
from cs410_rec.recommender import Recommender
from cs410_rec.vectors import CachedVectors
from cs410_search.index import NewsIndex, build_index

MODEL_PATH = Path(__file__).resolve().parent.parent / "model" / "logreg.json"
SEARCH_METHODS_BUILT_IN = {"bm25", "tfidf"}

# Method name -> a replacement function, e.g. {"bm25": fake_retrieve} in a test.
SEARCH: Dict[str, Retrieve] = {}
RANK: Dict[str, Rank] = {}


@dataclass(frozen=True)
class App:
    articles: Dict[str, Article]
    users: List[DemoUser]
    sample_data: bool
    shell: Shell
    index_directory: TemporaryDirectory
    recommender: Recommender

    @property
    def index_path(self) -> Path:
        return Path(self.index_directory.name) / "articles.sqlite"

    def retrieve(self, query: str, k: int, method: str):
        override = SEARCH.get(method)
        if override is not None:
            return override(query, k, method)
        if method in SEARCH_METHODS_BUILT_IN:
            # Streamlit caches the App across sessions. Open a connection per
            # search so it belongs to the thread performing the query.
            with NewsIndex(self.index_path) as index:
                return [(hit["news_id"], hit["score"]) for hit in index.retrieve(query, k, method)]
        return self.shell.retrieve(query, k, method)

    def rank(self, candidates, history, method: str):
        override = RANK.get(method)
        if override is not None:
            return override(candidates, history, method)
        if method in REC_METHODS:
            return self.recommender.rank(candidates, history, method)
        return self.shell.rank(candidates, history, method)

    def connected(self, method: str) -> bool:
        return method in SEARCH_METHODS_BUILT_IN or method in REC_METHODS or method in SEARCH or method in RANK


def build(data_dir: Path) -> App:
    articles = load_articles(data_dir)
    users = load_demo_users(data_dir, articles)
    index_directory = TemporaryDirectory(prefix="cs410-search-")
    index_path = Path(index_directory.name) / "articles.sqlite"
    try:
        build_index(data_dir / "articles.jsonl", index_path)
    except Exception:
        index_directory.cleanup()
        raise

    def fetch_vectors(news_ids):
        # One connection per call: the page runs searches on several threads.
        with NewsIndex(index_path) as index:
            return index.article_vectors(news_ids)

    recommender = Recommender(
        articles, CachedVectors(fetch_vectors), load_popularity(data_dir), LogReg.load(MODEL_PATH)
    )
    return App(
        articles=articles,
        users=users,
        sample_data=data_dir.resolve() == DEMO_DATA_DIR,
        shell=Shell(articles),
        index_directory=index_directory,
        recommender=recommender,
    )
