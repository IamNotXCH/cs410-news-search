"""Load prepared PENS impressions and their labels.

The files are the output of ``cs410_data/prepare_pens.py``:
``{split}_inputs.jsonl`` joined to ``{split}_labels.jsonl`` by ``impression_id``.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import List, Tuple

from cs410_app.data import read_jsonl
from cs410_rec.popularity import Popularity


@dataclass(frozen=True)
class Impression:
    impression_id: str
    user_id: str
    impression_time: str
    history: Tuple[dict, ...]
    candidates: Tuple[str, ...]
    clicked: frozenset


def load_split(data_dir: Path, split: str) -> List[Impression]:
    """Impressions of one split in time order, with the clicked candidates."""
    labels = {}
    for row in read_jsonl(Path(data_dir) / f"{split}_labels.jsonl"):
        labels[row["impression_id"]] = frozenset(
            item["news_id"] for item in row["candidates"] if item["clicked"]
        )
    impressions = []
    for row in read_jsonl(Path(data_dir) / f"{split}_inputs.jsonl"):
        impressions.append(Impression(
            impression_id=row["impression_id"],
            user_id=row["user_id"],
            impression_time=row["impression_time"],
            history=tuple(row["history"]),
            candidates=tuple(row["candidates"]),
            clicked=labels[row["impression_id"]],
        ))
    impressions.sort(key=lambda item: (item.impression_time, item.impression_id))
    return impressions


def load_popularity(data_dir: Path) -> Popularity:
    """Click counts over the whole training split; empty if there are no labels."""
    data_dir = Path(data_dir)
    if not (data_dir / "train_labels.jsonl").exists():
        return Popularity()
    return Popularity.from_impressions(load_split(data_dir, "train"))
