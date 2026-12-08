# cs410_app: the search page

The Streamlit page (`app.py`) and the code that connects it to search
(`cs410_search`) and recommendation (`cs410_rec`). How to run and use the page
is in the [README](../README.md).

## How it fits together

```
query ──> retrieve(query, k, method) ──> top-k articles ─┐
reader history ──> rank(candidates, history, method) ────┴─> fuse ranks ─> page
```

The page depends on two functions, fixed first so the three parts could be
built in parallel (`contracts.py`):

- `retrieve(query, k, method)` returns up to `k` `(news_id, score)` pairs, best
  first. `method` is `bm25` or `tfidf`.
- `rank(candidates, history, method)` returns every candidate as
  `(news_id, score, reason)`, best first. `method` is `popularity`, `profile`
  or `logreg`; `history` is a list of `{"news_id", "dwell_seconds"}`; `reason` may be `None`.

| File | Role |
| --- | --- |
| `app.py` | Page layout, sidebar, result cards, article page, URL state |
| `search.py` | `search()`: retrieve, rerank for a reader, fuse the two ranks |
| `wiring.py` | `build(data_dir)`: loads the data, builds or reuses the index, creates the recommender |
| `contracts.py` | The two interfaces and the shared types (`Article`, `SearchHit`, `RankedItem`) |
| `data.py` | Loads articles and picks the demo readers |
| `demo/` | 18 fictional articles and 4 readers for `--example` and the tests |

## Personalized order

`search()` keeps the retrieved articles and only changes their order:

```
final score = 0.7 × relevance rank + 0.3 × recommendation rank     (lower is better)
```

Ties keep the relevance order. The 0.7 weight was fixed in advance so that
personalization nudges the query's order instead of replacing it; it was not
tuned. With no reader, or a reader with no history, the page shows the plain
keyword order (the latter with a notice).

Each result's move is `relevance rank − final rank`, shown as **▲ n** or
**▼ n**. The reason from `rank` is shown only when the result moved up or stayed
in place, since it would not explain a result that personalization pushed down.
The reason rules themselves are in [cs410_rec/README.md](../cs410_rec/README.md#explanations).

## Page details

- **Demo readers.** `load_demo_users` takes each user's latest impression from
  the `*_inputs.jsonl` files and keeps the 11 with the longest histories (all
  have 30 clicks in our sample), plus one reader without history if there is one.
- **URL state.** The query and settings are mirrored in the URL (`q`, `user`,
  `search`, `rec`, `k`, `compare`). Clicking a result opens `?article=<id>` with
  the same parameters, so **Back** and the browser's back button restore the
  search, and a copied link reopens it.
- **Index cache.** The first start on a collection builds the SQLite index in
  `data/index/` (about 15 seconds for the PENS sample). Its file name hashes the
  articles file and `cs410_search/index.py`, so it is rebuilt only when either
  changes; older indexes for the same collection are deleted.
- **Data folders.** The page reads `cs410_data/prepared/`. If it is missing, the
  page explains how to get it instead of failing. `--example` uses `demo/`
  and marks the page as test mode.

## Extending

- **Another search or ranking method:** handle its name in
  `NewsIndex.retrieve` (`cs410_search/index.py`) or `Recommender.rank`
  (`cs410_rec/recommender.py`), then add it to `SEARCH_METHOD_LABELS` or
  `REC_METHOD_LABELS` in `app.py`, which list the choices on the page.
- **Another fusion weight:** `RELEVANCE_WEIGHT` in `search.py`.

## Tests

`python -m pytest tests/test_search.py` runs 13 tests on the example data:
fusion, plain and personalized search, the no-history fallback, reasons from
both recommenders, and index reuse.
