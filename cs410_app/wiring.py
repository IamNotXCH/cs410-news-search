"""Connect the page to data, search and recommendation.

This is the one place to change when A's ``retrieve`` and B's ``rank`` are
ready: register each delivered method in ``SEARCH`` or ``RANK``. Methods not
registered there are answered by the placeholder shell, and the page marks
them as not connected.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List

from cs410_app.contracts import Article, Rank, Retrieve
from cs410_app.data import DEMO_DATA_DIR, DemoUser, load_articles, load_demo_users
from cs410_app.shell import Shell

# Method name -> the project's function, e.g. {"bm25": a_module.retrieve}.
SEARCH: Dict[str, Retrieve] = {}
RANK: Dict[str, Rank] = {}


@dataclass(frozen=True)
class App:
    articles: Dict[str, Article]
    users: List[DemoUser]
    sample_data: bool
    shell: Shell

    def retrieve(self, query: str, k: int, method: str):
        return SEARCH.get(method, self.shell.retrieve)(query, k, method)

    def rank(self, candidates, history, method: str):
        return RANK.get(method, self.shell.rank)(candidates, history, method)

    @staticmethod
    def connected(method: str) -> bool:
        return method in SEARCH or method in RANK


def build(data_dir: Path) -> App:
    articles = load_articles(data_dir)
    return App(
        articles=articles,
        users=load_demo_users(data_dir, articles),
        sample_data=data_dir.resolve() == DEMO_DATA_DIR,
        shell=Shell(articles),
    )
