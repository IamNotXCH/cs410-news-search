# cs410_rec: personalized ranking, explanations and offline evaluation

`cs410_rec` scores a list of candidate news articles for one reader based on that reader's reading history. It returns every candidate in ranked order, each with an optional one-sentence reason. The package also contains the training and evaluation scripts used to compare the ranking methods on the PENS data.

It uses only the Python standard library.

## Features

- **Three ranking methods** that score the same candidates: popularity, a TF-IDF user profile, and a logistic regression.
- **Dwell-time weighting.** Articles a reader spent longer on count more in their profile.
- **Grounded explanations.** A reason appears only when concrete evidence supports it.
- **Leakage-free offline evaluation.** Rankings use only information from before each impression. Quality is measured with NDCG@10 and MRR@10, with paired differences between methods.

## How it fits together

```
cs410_data/prepare_pens.py  ->  prepared impressions + articles
cs410_search.index          ->  SQLite index that also serves article TF-IDF vectors
cs410_rec.train             ->  model/logreg.json   (fit on train, penalty chosen on tune)
cs410_rec.evaluate          ->  NDCG@10 / MRR@10 per method (tune or test split)
cs410_app (web page)        ->  calls Recommender.rank() for the selected reader
```

The web page retrieves articles with BM25, asks `cs410_rec` to rank the same articles for the selected reader, and merges the two rankings with `0.7 × relevance rank + 0.3 × recommendation rank` (lower is better, defined in `cs410_app/search.py`).

## Requirements

- Python 3.8 or newer. No third-party packages.
- Prepared PENS data (`articles.jsonl`, `{train,tune,test}_inputs.jsonl`, `{train,tune,test}_labels.jsonl`). See the [README](../README.md#quick-start).
- A search index built with `cs410_search.index`. Article vectors come from it. See [Reproducing the experiments](../README.md#reproducing-the-experiments).

## Quick start

Run all commands from the repository root. The examples assume the prepared data is in `cs410_data/prepared/` and the index is at `data/news-index.sqlite`.

**Train** the logistic regression on the train split and choose its penalty on the tune split:

```bash
python -m cs410_rec.train \
  --data-dir cs410_data/prepared --index data/news-index.sqlite --out data/logreg.json
```

`--out` must be a new path. Training takes under a minute on the full sample. The same data and index always produce the same model.

**Evaluate** the methods on a split:

```bash
python -m cs410_rec.evaluate \
  --data-dir cs410_data/prepared --index data/news-index.sqlite \
  --split test --model model/logreg.json --out data/results/test.json
```

`--split` is `train`, `tune` or `test` (default `tune`). `--k` sets the cutoff of the metrics (default 10). Without `--model` the logistic regression is skipped. Evaluation takes about 10 seconds.

**Rank in code:**

```python
from pathlib import Path
from cs410_app.data import load_articles
from cs410_rec.data import load_popularity, load_split
from cs410_rec.logreg import LogReg
from cs410_rec.recommender import Recommender
from cs410_rec.vectors import CachedVectors
from cs410_search.index import NewsIndex

data_dir = Path("cs410_data/prepared")
articles = load_articles(data_dir)
impression = load_split(data_dir, "test")[0]

with NewsIndex("data/news-index.sqlite") as index:
    recommender = Recommender(
        articles,
        CachedVectors(index.article_vectors),
        load_popularity(data_dir),
        LogReg.load("model/logreg.json"),
    )
    ranked = recommender.rank(list(impression.candidates), list(impression.history), "logreg")

for item in ranked[:3]:
    print(item.news_id, item.score, item.reason)   # RankedItem(news_id, score, reason)
```

`rank(candidates, history, method)` returns every candidate, best first. `method` is `"popularity"`, `"profile"` or `"logreg"`. `history` is a list of `{"news_id": ..., "dwell_seconds": ...}` dicts in time order, and `dwell_seconds` may be `None`. `reason` is `None` when no evidence passes its threshold.

Scores are meaningful only inside one call. Popularity scores are click counts, profile scores are cosine similarities between 0 and 1, and logistic regression scores are logits that can be negative. Do not compare scores across methods or show them to users.

## Ranking methods

| Method | What it scores | Notes |
| --- | --- | --- |
| `popularity` | Clicks the article received in the train split | Same ranking for every reader. The reference point for personalization. |
| `profile` | Cosine similarity between the candidate and the reader's profile | The profile is the dwell-weighted mean of the TF-IDF vectors of the reader's last 30 clicks. |
| `logreg` | Predicted click probability (ranked by the logit) | Features: profile cosine, category share, popularity. |
| `profile_equal` | Same as `profile` with every click weighted 1 | Used in evaluation only, to measure what dwell time contributes. |

**Dwell-time weight.** Each history click gets a weight from its dwell time `t` in seconds:

```
weight(t) = 1 + ln(1 + min(t, 180)) / ln(181)
```

The weight runs from 1 to 2. Missing or invalid dwell times get weight 1, and time beyond 180 seconds is capped.

**Logistic regression features** (one row per candidate):

| Feature | Meaning |
| --- | --- |
| `profile_cosine` | Cosine similarity to the dwell-weighted profile |
| `category_share` | Dwell-weighted share of the reader's last 30 clicks that fall in the candidate's category |
| `popularity` | `log(1 + 1000 × clicks / impressions seen)`, so training rows (which see earlier impressions only) and evaluation impressions (which see the whole train split) have comparable values |

Features are standardized and the weights are fitted with Newton's method and a ridge penalty (`l2`). The bias is not penalized. `train` tries `l2` in `0.1, 1, 10, 100, 1000, 10000` (override with `--l2`) and saves the one with the best NDCG@10 on the tune split.

**No usable history.** When a reader has no history, or none of their history articles has a vector, `profile` and `profile_equal` fall back to popularity. The logistic regression sets `profile_cosine` to 0 in that case, and also sets `category_share` to 0 when the history is empty.

## Explanations

Every ranked item carries a `reason`, which is `None` unless evidence passes a threshold.

| Reason | Evidence required | Sentence |
| --- | --- | --- |
| Content similarity | Cosine similarity of at least 0.10 to the most similar article the reader read | `Similar to "<title>", which you read` |
| Category | The candidate's category covers at least 20% of the reader's recent clicks and at least 3 articles. The catch-all `news` category is excluded. | `8 of your last 20 articles were in Sports`, or `All 5 of your recent articles were in Sports` |
| Popularity | At least 2 clicks by other readers in the train split | `Clicked 11 times by other readers` |

Which reasons each method tries:

- `profile`: content similarity first, then category.
- `logreg`: only the features that raised that candidate's own score, strongest first. A reason never cites evidence that counted against the article.
- `popularity`, and the empty-history fallback: popularity.

On the web page, a reason is shown when personalization moved the result up or left it in place. Results moved down show none. In a check of 220 searches (11 demo readers, 20 queries, 10 results each), 74% of the results that moved up had a reason under `profile` and 76% under `logreg`. The similarity threshold of 0.10 comes from that check: the median cosine similarity between evaluation candidates and a reader's profile is about 0.11, so a threshold of 0.15 left about 70% of moved-up results without a reason.

## Evaluation

**Protocol.**

- Each impression is ranked on its own, with all of its candidates, using only the history that existed before it.
- NDCG@10 and MRR@10 are computed per impression and averaged over impressions.
- Candidates with equal scores are ordered by a fixed hash of the impression and article IDs, so the result does not depend on how article IDs are numbered.
- `random` is the reference row: every candidate has the same score, so the hash decides the order.
- Popularity counts come from the train split only.
- The test split is evaluated once, after the model is frozen.

**Metrics.** NDCG@10 gives a clicked article in the top 10 a credit of `1 / log2(rank + 1)` and divides the total by the best score possible for that impression. MRR@10 is `1 / rank` of the first clicked article in the top 10, and 0 when there is none.

**Paired differences.** `evaluate` also reports the mean of the per-impression difference between two methods with its standard error:

- `dwell_weighted_minus_equal`: `profile` minus `profile_equal`.
- `logreg_minus_profile`: `logreg` minus `profile`.

**Results.** 1,000 impressions per split, about 31 candidates each. The train split has 5,000 impressions (152,419 candidate rows, 9,383 clicks).

| Method | Tune NDCG@10 | Tune MRR@10 | Test NDCG@10 | Test MRR@10 |
| --- | ---: | ---: | ---: | ---: |
| Random | 0.2022 | 0.1677 | 0.2149 | 0.1786 |
| Popularity | 0.2083 | 0.1783 | 0.2157 | 0.1801 |
| Profile, equal weights | 0.2574 | 0.2292 | 0.2891 | 0.2601 |
| Profile, dwell-weighted | 0.2580 | 0.2289 | 0.2892 | 0.2613 |
| Logistic regression | 0.2814 | 0.2507 | 0.3102 | 0.2831 |

| Paired difference | Split | NDCG@10 (stderr) | MRR@10 (stderr) |
| --- | --- | ---: | ---: |
| Dwell-weighted minus equal weights | Tune | +0.0006 (0.0011) | -0.0003 (0.0012) |
| | Test | +0.0001 (0.0012) | +0.0012 (0.0014) |
| Logistic regression minus profile | Tune | +0.0235 (0.0063) | +0.0218 (0.0076) |
| | Test | +0.0210 (0.0062) | +0.0218 (0.0074) |

What the results show:

- Both personalized methods beat the random order by 35% to 44% in NDCG@10 on the test split.
- Logistic regression leads the profile by about 3.4 standard errors on the test split, and by a similar margin on the tune split.
- Dwell-time weighting and equal weighting perform the same on this sample.
- Popularity matches the random order. It counts clicks from 5,000 impressions over 20,439 articles, so most candidates have no clicks and tie at 0.
- The six `l2` values give tune NDCG@10 between 0.2808 and 0.2814, so the selected value (1000) performs the same as its neighbors.
- No impression in the sample has an empty history, so the popularity fallback for new readers is covered by unit tests only.

## Configuration

| Constant | Value | File | Meaning |
| --- | --- | --- | --- |
| `DWELL_CAP_SECONDS` | 180 | `profile.py` | Dwell time beyond this adds no weight |
| `HISTORY_LIMIT` | 30 | `profile.py` | Latest clicks used for the profile and category share |
| `SIMILARITY_MIN` | 0.10 | `recommender.py` | Content-similarity reason threshold |
| `CATEGORY_SHARE_MIN` | 0.20 | `recommender.py` | Share of recent clicks needed for a category reason |
| `CATEGORY_READS_MIN` | 3 | `recommender.py` | Clicks in the category needed for a category reason |
| `POPULARITY_CLICKS_MIN` | 2 | `recommender.py` | Clicks by other readers needed for a popularity reason |
| `RELEVANCE_WEIGHT` | 0.7 | `cs410_app/search.py` | Weight of the relevance rank when the page merges rankings |

Changing a ranking constant (`DWELL_CAP_SECONDS`, `HISTORY_LIMIT`) changes the features, so retrain the model afterwards. Reason thresholds affect only the sentences and leave the order and the metrics unchanged.

## Data formats

**Inputs** (`{split}_inputs.jsonl`, one impression per line):

```json
{"impression_id": "valid.tsv:88406", "user_id": "U15139", "impression_time": "2019-07-05T01:08:58",
 "history": [{"news_id": "N91269", "dwell_seconds": 201, "exposure_time": "2019-06-15T01:21:01"}],
 "candidates": ["N101511", "N114712"]}
```

**Labels** (`{split}_labels.jsonl`), joined to the inputs by `impression_id`:

```json
{"impression_id": "valid.tsv:88406",
 "candidates": [{"news_id": "N101511", "clicked": 0, "dwell_seconds": null}]}
```

The `test` split is built from `valid.tsv`. The labels hold the outcome of the impression and are used only for training and for scoring, never as ranking input.

**Model** (`model/logreg.json`): `features`, `mean`, `std` (feature standardization), `weights` (on standardized features), `bias`, `l2`, plus training statistics `train_impressions`, `train_rows`, `train_clicks`, `tune_impressions` and `tune_ndcg_by_l2`.

**Evaluation output** (`--out`): `split`, `k`, `impressions`, `candidates`, `clicks`, `empty_history_impressions`, `articles_without_vector`, `train_impressions_for_popularity`, `metrics` (`ndcg` and `mrr` per method), `dwell_weighted_minus_equal` and `logreg_minus_profile` (each with `mean` and `stderr` for `ndcg` and `mrr`).

## Project layout

| File | Role |
| --- | --- |
| `recommender.py` | `Recommender`: scores candidates with each method, orders them, and writes reasons |
| `profile.py` | Dwell weights, reader profile, category shares |
| `features.py` | Feature rows for the logistic regression and training rows with time-correct popularity |
| `logreg.py` | Logistic regression with standardization, ridge penalty and Newton's method |
| `popularity.py` | Click counts and the popularity feature |
| `metrics.py` | NDCG@k, MRR@k and the hash tie-break |
| `data.py` | Loads impressions and labels, and train-split popularity |
| `vectors.py` | Cache around the index's article-vector lookup |
| `train.py` | Command: fit the model and choose `l2` |
| `evaluate.py` | Command: metrics, random reference and paired differences |
| `service.py` | Adapter that registers the methods with a page's `RANK` table. The current page builds `Recommender` directly in `cs410_app/wiring.py`. |

## Tests

```bash
python -m pytest tests/test_rec.py
```

The 23 tests cover the dwell weight and profile, the metrics and the tie-break, popularity features without leakage, training the logistic regression and saving it, the ranking methods including the empty-history fallback, every reason rule, and the page adapter.
