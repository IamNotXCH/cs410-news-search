# PENS data preparation

This pipeline converts PENS news and impression logs into an article collection for BM25 and TF-IDF, plus chronological train, tune, and test splits for recommendation. It uses Python 3 and the standard library.

## Reproduce the project sample

Obtain the files from the [official PENS page](https://msnews.github.io/pens.html) under the [Microsoft Research license](https://github.com/msnews/MIND/blob/master/MSR%20License_Data.pdf). Put `news.tsv` (article metadata and text), `train.tsv` and `valid.tsv` (logged impressions) in `data/PENS/`, or point `--data-dir` at their existing directory. Run from the repository root:

```bash
python3 cs410_data/prepare_pens.py \
  --data-dir data/PENS \
  --out-dir cs410_data/prepared \
  --tune-from 2019-07-01 \
  --test-from 2019-07-05
```

The output path must be new. The Streamlit app reads `cs410_data/prepared/` by default. To try the same pipeline with the bundled fictional TSVs, run:

```bash
python3 cs410_data/prepare_pens.py \
  --data-dir cs410_data/fixture \
  --out-dir cs410_data/prepared-smoke \
  --tune-from 2019-07-01 \
  --test-from 2019-07-05
```

## How the pipeline works

1. **Split and sample by impression.** Assign each source row to a date window using its `start` timestamp. Uniformly sample whole impressions within each window using reservoir sampling and seed 410. The size flags `--train-size`, `--tune-size`, and `--test-size` set the sampling targets. Filtering happens after sampling, so compare the delivered counts in `summary.json`.
2. **Clean the reading history.** Align `ClicknewsID`, `dwelltime`, and `exposure_time` by position. Keep exposures strictly before the target impression and retain up to the 30 most recent events by default. If dwell times cannot be aligned, keep the history with null durations. If exposure times cannot be aligned, use an empty history. Timestamps retain the source clock time without a timezone offset.
3. **Build candidates and labels.** Combine the recorded clicked (`pos`) and unclicked (`neg`) articles, deduplicate unclicked IDs, and sort the IDs to remove the source's clicked-first grouping. Keep the click flag and the target impression's post-click dwell time in a separate label file. Drop invalid candidate groups and groups with a missing candidate article.
4. **Join articles.** Scan `news.tsv` for article IDs referenced by sampled candidates and histories. Keep article text and metadata, and remove unresolved history events from the exported inputs.

## Output contract

| Path in the output folder | Contents |
| --- | --- |
| `articles.jsonl` | One row per article with `news_id`, `title`, `body`, `category`, and `topic`. |
| `{train,tune,test}_inputs.jsonl` | One row per impression with `impression_id`, `user_id`, `impression_time`, `history`, and `candidates`. Each history entry has `news_id`, `dwell_seconds` (integer or null), and `exposure_time`. Candidates are an array of article IDs. |
| `{train,tune,test}_labels.jsonl` | One row per impression with `impression_id` and candidate labels. Each candidate label has `news_id`, `clicked` (0 or 1), and `dwell_seconds` for the current click when available. |
| `summary.json` | Source date ranges, sample settings, delivered counts, article coverage, and cleaning diagnostics. |

Join inputs and labels by `impression_id` and candidate records by `news_id`. The ID is generated from the original TSV filename and record number. Use history dwell time to build ranking features. Use the current impression's labels for supervision and evaluation, and reserve the test labels for the final evaluation. The project’s `test` split comes from the later PENS impression log in `valid.tsv`. Search evaluation uses separately authored queries because the PENS files used here contain no search queries.

## Verified project run

| Split | Impression dates (2019) | Source impressions | Sampled and delivered |
| --- | --- | ---: | ---: |
| Train | June 14–30 | 308,883 | 5,000 |
| Tune | July 1–4 | 91,117 | 1,000 |
| Test | July 5–12 | 100,000 | 1,000 |

The processed sample contains **7,000 impressions** and **20,439 unique articles**, with **zero unresolved article IDs** in this run. Raw PENS files and generated data stay local. The repository includes the [aggregate run summary](../docs/pens-run-summary.json) and [fictional fixtures](fixture/).
