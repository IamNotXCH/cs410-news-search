"""Connect the page to data, search and recommendation.

Search uses an index built from the selected article collection. Recommendation
methods can be registered in ``RANK`` as they become available.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Dict, List

from cs410_app.contracts import Article, Rank, Retrieve
from cs410_app.data import DEMO_DATA_DIR, DemoUser, load_articles, load_demo_users
from cs410_app.shell import Shell
from cs410_search.index import NewsIndex, build_index

# Method name -> the project's function, e.g. {"bm25": a_module.retrieve}.
SEARCH: Dict[str, Retrieve] = {}
RANK: Dict[str, Rank] = {}


@dataclass(frozen=True)
class App:
    articles: Dict[str, Article]
    users: List[DemoUser]
    sample_data: bool
    shell: Shell
    index_directory: TemporaryDirectory

    def retrieve(self, query: str, k: int, method: str):
        override = SEARCH.get(method)
        if override is not None:
            return override(query, k, method)
        if method in {"bm25", "tfidf"}:
            # Streamlit caches the App across sessions. Open a connection per
            # search so it belongs to the thread performing the query.
            with NewsIndex(Path(self.index_directory.name) / "articles.sqlite") as index:
                return [(hit["news_id"], hit["score"]) for hit in index.retrieve(query, k, method)]
        return self.shell.retrieve(query, k, method)

    def rank(self, candidates, history, method: str):
        return RANK.get(method, self.shell.rank)(candidates, history, method)

    @staticmethod
    def connected(method: str) -> bool:
        return method in {"bm25", "tfidf"} or method in SEARCH or method in RANK


def build(data_dir: Path) -> App:
    articles = load_articles(data_dir)
    users = load_demo_users(data_dir, articles)
    index_directory = TemporaryDirectory(prefix="cs410-search-")
    try:
        build_index(data_dir / "articles.jsonl", Path(index_directory.name) / "articles.sqlite")
    except Exception:
        index_directory.cleanup()
        raise
    return App(
        articles=articles,
        users=users,
        sample_data=data_dir.resolve() == DEMO_DATA_DIR,
        shell=Shell(articles),
        index_directory=index_directory,
    )
