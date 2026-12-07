"""Load articles and demo users from a prepared data directory.

The directory has the layout written by ``cs410_data/prepare_pens.py``:
``articles.jsonl`` plus one or more ``*_inputs.jsonl`` files. The repository
ships a small fictional one in ``cs410_app/demo``; a local PENS run such as
``cs410_data/prepared`` works the same way.
"""

from __future__ import annotations

import json
from collections import Counter
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, Iterator, List, Tuple

from cs410_app.contracts import Article

# The PENS sample made by cs410_data/prepare_pens.py; the page uses it by default.
PREPARED_DATA_DIR = Path(__file__).resolve().parent.parent / "cs410_data" / "prepared"
# Small fictional example set shipped with the repository (``--example``).
DEMO_DATA_DIR = Path(__file__).resolve().parent / "demo"


@dataclass(frozen=True)
class DemoUser:
    user_id: str
    label: str
    # The history of the user's latest impression in the data, oldest first.
    history: Tuple[dict, ...]


def read_jsonl(path: Path) -> Iterator[dict]:
    with path.open(encoding="utf-8") as handle:
        for line in handle:
            if line.strip():
                yield json.loads(line)


def load_articles(data_dir: Path) -> Dict[str, Article]:
    return {
        row["news_id"]: Article(**{field: row[field] for field in Article.__dataclass_fields__})
        for row in read_jsonl(data_dir / "articles.jsonl")
    }


def load_demo_users(data_dir: Path, articles: Dict[str, Article], limit: int = 12) -> List[DemoUser]:
    """Pick users for the demo: each user's latest impression, longest histories first.

    Users without any history are kept (one at most) so the fallback can be shown.
    """
    latest: Dict[str, dict] = {}
    for path in sorted(data_dir.glob("*_inputs.jsonl")):
        for row in read_jsonl(path):
            current = latest.get(row["user_id"])
            if current is None or row["impression_time"] > current["impression_time"]:
                latest[row["user_id"]] = row
    rows = sorted(latest.values(), key=lambda row: (-len(row["history"]), row["user_id"]))
    with_history = [row for row in rows if row["history"]][: max(limit - 1, 1)]
    without_history = [row for row in rows if not row["history"]][:1]
    users = []
    for row in with_history + without_history:
        history = tuple(event for event in row["history"] if event["news_id"] in articles)
        users.append(DemoUser(row["user_id"], describe(history, articles), history))
    return users


def describe(history: Tuple[dict, ...], articles: Dict[str, Article]) -> str:
    if not history:
        return "no reading history"
    categories = Counter(articles[event["news_id"]].category for event in history)
    top = ", ".join(name for name, _ in categories.most_common(2))
    return f"{len(history)} articles read, mostly {top}"
