"""Prepare chronological PENS samples for the CS 410 ranking experiments."""

import argparse
import csv
import json
import os
import random
import tempfile
from collections import Counter
from datetime import date, datetime
from pathlib import Path


def tsv_rows(path, columns, stats):
    with path.open(encoding="utf-8-sig", newline="") as handle:
        rows = csv.reader(handle, delimiter="\t")
        header = next(rows, [])
        if not all(column in header for column in columns):
            raise ValueError(f"Unexpected header in {path}: {header}")
        indices = [header.index(column) for column in columns]
        for number, row in enumerate(rows, 2):
            stats["rows"] += 1
            if len(row) != len(header):
                stats["wrong_column_count"] += 1
                continue
            yield number, [row[index] for index in indices]


def parse_time(value):
    try:
        return datetime.strptime(value, "%m/%d/%Y %I:%M:%S %p")
    except ValueError:
        return None


def aligned_durations(value, size, stats, key):
    items = value.split()
    if len(items) != size:
        stats[key] += 1
        return [None] * size
    return [int(item) if item.isascii() and item.isdecimal() else None for item in items]


def sample_impressions(directory, tune_from, test_from, limits, seed, stats):
    samples = {name: [] for name in limits}
    seen = Counter()
    rng = random.Random(seed)
    columns = ("UserID", "ClicknewsID", "dwelltime", "exposure_time",
               "pos", "neg", "start", "dwelltime_pos")
    observed = {}
    for filename in ("train.tsv", "valid.tsv"):
        source_stats = stats[filename]
        earliest = latest = None
        for number, values in tsv_rows(directory / filename, columns, source_stats):
            # PENS start begins with a date. Parse the full timestamp for sampled rows.
            try:
                month, day, year = map(int, values[6].split(" ", 1)[0].split("/"))
                current = date(year, month, day)
            except ValueError:
                source_stats["invalid_start_date"] += 1
                continue
            earliest = current if earliest is None else min(earliest, current)
            latest = current if latest is None else max(latest, current)
            split = "train" if current < tune_from else "tune" if current < test_from else "test"
            seen[split] += 1
            sample = samples[split]
            index = rng.randrange(seen[split]) if len(sample) >= limits[split] else len(sample)
            if index >= limits[split]:
                continue
            item = (f"{filename}:{number}", values)
            if index == len(sample):
                sample.append(item)
            else:
                sample[index] = item
        observed[filename] = [earliest, latest]
    return samples, dict(seen), observed


def prepare_impression(identifier, values, history_limit, stats):
    user, history_ids, dwell, exposure, clicked_ids, unclicked_ids, start_text, clicked_dwell = values
    start = parse_time(start_text)
    if start is None or not user:
        stats["invalid_start_or_user"] += 1
        return None
    positives = clicked_ids.split()
    negatives = set(unclicked_ids.split())
    if not positives or not negatives or negatives.intersection(positives) or len(set(positives)) != len(positives):
        stats["invalid_candidate_group"] += 1
        return None
    durations = aligned_durations(clicked_dwell, len(positives), stats, "clicked_duration_mismatch")
    positive_dwell = dict(zip(positives, durations))
    candidates = sorted(negatives.union(positives))

    history_ids = history_ids.split()
    times = exposure.split("#TAB#") if exposure else []
    history = []
    if len(times) != len(history_ids):
        stats["history_time_mismatch"] += 1
    else:
        durations = aligned_durations(dwell, len(history_ids), stats, "history_duration_mismatch")
        for news_id, seconds, time_text in zip(history_ids, durations, times):
            event = parse_time(time_text)
            if event is None or event >= start:
                stats["history_invalid_or_not_earlier"] += 1
                continue
            history.append((event, news_id, seconds))
    history.sort(key=lambda item: item[0])
    return {
        "impression_id": identifier, "user_id": user, "impression_time": start.isoformat(),
        "history": [
            {"news_id": news_id, "dwell_seconds": seconds, "exposure_time": event.isoformat()}
            for event, news_id, seconds in history[-history_limit:]
        ],
        "candidates": candidates,
    }, {
        "impression_id": identifier,
        "candidates": [
            {"news_id": news_id, "clicked": int(news_id in positive_dwell),
             "dwell_seconds": positive_dwell.get(news_id)}
            for news_id in candidates
        ],
    }


def write_jsonl(handle, row):
    handle.write(json.dumps(row, ensure_ascii=False) + "\n")


def write_articles(path, target, needed, stats):
    found = set()
    columns = ("News ID", "Headline", "News body", "Category", "Topic")
    fields = ("news_id", "title", "body", "category", "topic")
    with target.open("w", encoding="utf-8") as handle:
        for _, values in tsv_rows(path, columns, stats):
            news_id = values[0]
            if news_id in needed and news_id not in found:
                write_jsonl(handle, dict(zip(fields, values)))
                found.add(news_id)
            if found == needed:
                break
    return found


def write_splits(splits, directory, found, stats):
    delivered = {}
    for name, pairs in splits.items():
        count = 0
        with (directory / f"{name}_inputs.jsonl").open("w", encoding="utf-8") as inputs, \
             (directory / f"{name}_labels.jsonl").open("w", encoding="utf-8") as labels:
            for row, gold in sorted(pairs, key=lambda pair: pair[0]["impression_time"]):
                if not all(news_id in found for news_id in row["candidates"]):
                    stats["sample"][f"{name}_missing_candidate_group"] += 1
                    continue
                row["history"] = [event for event in row["history"] if event["news_id"] in found]
                if not row["history"]:
                    stats["sample"][f"{name}_no_history"] += 1
                write_jsonl(inputs, row)
                write_jsonl(labels, gold)
                count += 1
        if not count:
            raise ValueError(f"No usable impressions in {name}")
        delivered[name] = count
    return delivered


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data-dir", required=True, type=Path)
    parser.add_argument("--out-dir", required=True, type=Path)
    parser.add_argument("--tune-from", required=True, type=date.fromisoformat)
    parser.add_argument("--test-from", required=True, type=date.fromisoformat)
    parser.add_argument("--train-size", type=int, default=5000)
    parser.add_argument("--tune-size", type=int, default=1000)
    parser.add_argument("--test-size", type=int, default=1000)
    parser.add_argument("--history-limit", type=int, default=30)
    parser.add_argument("--seed", type=int, default=410)
    args = parser.parse_args()
    limits = {"train": args.train_size, "tune": args.tune_size, "test": args.test_size}
    if args.tune_from >= args.test_from or min(*limits.values(), args.history_limit) < 1:
        parser.error("cutoffs must be increasing and sizes must be positive")
    if args.out_dir.exists():
        parser.error("output directory already exists; choose a new directory")

    csv.field_size_limit(32 * 1024 * 1024)
    stats = {name: Counter() for name in ("train.tsv", "valid.tsv", "news.tsv", "sample")}
    splits, eligible, observed = sample_impressions(
        args.data_dir, args.tune_from, args.test_from, limits, args.seed, stats
    )
    print(f"Scanned impression files: {eligible}", flush=True)
    needed = set()
    prepared = {}
    for name, sample in splits.items():
        prepared[name] = []
        for identifier, values in sample:
            pair = prepare_impression(identifier, values, args.history_limit, stats["sample"])
            if pair:
                row, _ = pair
                prepared[name].append(pair)
                needed.update(row["candidates"])
                needed.update(event["news_id"] for event in row["history"])
    args.out_dir.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=args.out_dir.parent) as temporary:
        directory = Path(temporary) / "output"
        directory.mkdir()
        found = write_articles(args.data_dir / "news.tsv", directory / "articles.jsonl", needed, stats["news.tsv"])
        delivered = write_splits(prepared, directory, found, stats)
        summary = {
            "seed": args.seed, "tune_from": args.tune_from, "test_from": args.test_from,
            "history_limit": args.history_limit, "sample_targets": limits, "source_date_ranges": observed,
            "impressions_by_date_split": eligible, "delivered_impressions": delivered,
            "articles": len(found), "missing_article_ids": len(needed - found), "diagnostics": stats,
        }
        (directory / "summary.json").write_text(json.dumps(summary, indent=2, default=str) + "\n", encoding="utf-8")
        os.rename(directory, args.out_dir)
    print(f"Wrote {delivered} and {len(found)} articles to {args.out_dir}", flush=True)


if __name__ == "__main__":
    main()
