"""Connect the page to data, search and recommendation.

Search uses an index built from the selected article collection, and
recommendation uses the project's ranking methods on that same index. The index
is saved under ``data/index/`` and reused until the articles or the indexing
code change, so only the first start on a collection waits for it.
Entries in ``SEARCH`` or ``RANK`` replace a built-in method, which is useful
in tests; methods with neither fall back to the placeholder shell, and the page
marks them as not connected.
"""

from __future__ import annotations

import hashlib
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List

from cs410_app.contracts import REC_METHODS, Article, Rank, Retrieve
from cs410_app.data import DEMO_DATA_DIR, DemoUser, load_articles, load_demo_users
from cs410_app.shell import Shell
from cs410_rec.data import load_popularity
from cs410_rec.logreg import LogReg
from cs410_rec.recommender import Recommender
from cs410_rec.vectors import CachedVectors
from cs410_search import index as index_module
from cs410_search.index import NewsIndex, build_index

REPO_DIR = Path(__file__).resolve().parent.parent
MODEL_PATH = REPO_DIR / "model" / "logreg.json"
INDEX_DIR = REPO_DIR / "data" / "index"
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
    index_path: Path
    recommender: Recommender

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


def index_for(articles_path: Path, index_dir: Path = INDEX_DIR) -> Path:
    """Return a search index for ``articles_path``, building it if needed.

    The file name depends on the articles file (path, size, modification time)
    and on the indexing code, so a changed collection or a new version of
    ``cs410_search.index`` gets a fresh index. Older indexes for the same
    collection are removed.
    """
    articles_path = articles_path.resolve()
    stat = articles_path.stat()
    collection = hashlib.sha1(str(articles_path).encode()).hexdigest()[:10]
    version = hashlib.sha1(
        f"{stat.st_size}:{stat.st_mtime_ns}:".encode() + Path(index_module.__file__).read_bytes()
    ).hexdigest()[:10]
    index_path = index_dir / f"{collection}-{version}.sqlite"
    if not index_path.exists():
        try:
            build_index(articles_path, index_path)
        except FileExistsError:  # another process finished it first
            pass
        for old in index_dir.glob(f"{collection}-*.sqlite"):
            if old != index_path:
                old.unlink(missing_ok=True)
    return index_path


def build(data_dir: Path) -> App:
    articles = load_articles(data_dir)
    users = load_demo_users(data_dir, articles)
    index_path = index_for(data_dir / "articles.jsonl")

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
        index_path=index_path,
        recommender=recommender,
    )
