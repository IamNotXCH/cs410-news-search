# Explainable Personalized News Search

CS 410 final project by Chenhao Xu, Zhongjie Dai and Chengyu Yin.

A keyword search page for news articles. Results come from BM25 (or TF-IDF), and
when you pick a reader they are reordered by that reader's click history. A
result that moves up shows a short reason, such as the article the reader read
that it resembles. The data is a sample of [Microsoft PENS](https://msnews.github.io/pens.html),
a real news-reading log with click histories and reading times.

How each part works:

- Data preparation: [cs410_data/README.md](cs410_data/README.md)
- Data and keyword retrieval (BM25, TF-IDF), with formulas: [docs/REPORT_DATA_PREPARATION.md](docs/REPORT_DATA_PREPARATION.md)
- Recommendation, reasons and their evaluation: [cs410_rec/README.md](cs410_rec/README.md)
- The page, rank fusion and the module interfaces: [cs410_app/README.md](cs410_app/README.md)
- Search evaluation: [search_eval/README.md](search_eval/README.md)
- Slides: [ppt/CS410_News_Search_Final.pptx](ppt/CS410_News_Search_Final.pptx)

## Quick start

Requires Python 3.11+ (tested on 3.12 and 3.13) with SQLite FTS5, which the
standard python.org and conda builds include.

```bash
git clone https://github.com/IamNotXCH/cs410-news-search.git
cd cs410-news-search
pip install -r requirements.txt
```

The page reads the prepared PENS sample from `cs410_data/prepared/`. PENS may not
be redistributed, so it is not in the repository. Get it in one of two ways:

- **Course staff:** [download the prepared PENS sample (ZIP) from Google Drive](https://drive.google.com/file/d/1AoDb-VkS1O2XCJEWws75FynNSZ21lsvx/view?usp=sharing).
  Unzip it into `cs410_data/` so that `cs410_data/prepared/articles.jsonl` exists.
- **From the original PENS files:** put `news.tsv`, `train.tsv` and `valid.tsv` in
  `data/PENS/` and run the command below. The fixed seed
  reproduces our sample; `cs410_data/prepared/summary.json` should match
  [docs/pens-run-summary.json](docs/pens-run-summary.json).

  ```bash
  python cs410_data/prepare_pens.py --data-dir data/PENS --out-dir cs410_data/prepared \
    --tune-from 2019-07-01 --test-from 2019-07-05
  ```

Then start the page and open http://localhost:8501:

```bash
streamlit run app.py
```

The first start builds a search index under `data/index/` (about 15 seconds);
later starts reuse it. Without the PENS data, `streamlit run app.py -- --example`
runs the page on a small set of fictional articles in `cs410_app/demo/`.

## Using the page

- **Search.** Type a keyword, or click one of the example queries. Each result
  shows its title, category, topic and the start of the article.
- **Demo user** (sidebar). Pick one of 11 PENS readers; their recent reading
  history appears in the sidebar. The same results are reordered for that
  reader. **▲ n** / **▼ n** show how far a result moved, and a result that moved
  up or stayed in place may show a green 💡 reason. Choose **None** for plain
  keyword search.
- **Advanced** (sidebar). Search method (BM25 or TF-IDF), recommendation method
  (profile, logistic regression or popularity), number of results (5–20), and
  **Compare with unpersonalized results**, which shows both orders side by side.
- **Article page.** Click a result to read the whole article. **← Back to
  results** or the browser's back button returns to the same search. The query
  and settings are kept in the URL, so a copied link reopens the same search.

## Reproducing the experiments

Run from the repository root after the data is in `cs410_data/prepared/`.

```bash
# search index used by training and evaluation (~15 s)
python -m cs410_search.index build --articles cs410_data/prepared/articles.jsonl \
  --index data/news-index.sqlite

# logistic regression: fit on train, pick L2 on tune (~25 s); same as the bundled model/logreg.json
python -m cs410_rec.train --data-dir cs410_data/prepared --index data/news-index.sqlite \
  --out data/logreg.json

# recommendation: NDCG@10 and MRR@10 on the test split (~10 s)
python -m cs410_rec.evaluate --data-dir cs410_data/prepared --index data/news-index.sqlite \
  --split test --model model/logreg.json

# search: NDCG@5 of BM25 and TF-IDF from the relevance labels
python -m search_eval.evaluate score

# unit tests (use only the fictional example data)
python -m pytest
```

To try the preparation script without PENS, run it on the fictional
PENS-format files in `cs410_data/fixture/`:

```bash
python cs410_data/prepare_pens.py --data-dir cs410_data/fixture --out-dir cs410_data/prepared-smoke \
  --tune-from 2019-07-01 --test-from 2019-07-05
```

Results on our sample:

| Recommendation (1,000 test impressions) | NDCG@10 | MRR@10 |
| --- | ---: | ---: |
| Random order | 0.215 | 0.179 |
| Popularity | 0.216 | 0.180 |
| TF-IDF profile | 0.289 | 0.261 |
| Logistic regression | **0.310** | **0.283** |

| Search (10 queries, graded top 5) | NDCG@5 | Relevant in top 5 |
| --- | ---: | ---: |
| BM25 | **0.943** | 4.9 |
| TF-IDF | 0.753 | 4.2 |

## Repository layout

| Path | Contents |
| --- | --- |
| `app.py` | The Streamlit page |
| `cs410_app/` | Search-and-rerank logic, connection to the modules, interfaces, example data ([details](cs410_app/README.md)) |
| `cs410_data/` | PENS preparation script and a tiny fictional PENS-format fixture ([details](cs410_data/README.md)) |
| `cs410_search/` | SQLite index: BM25, TF-IDF search and article vectors ([details](docs/REPORT_DATA_PREPARATION.md#keyword-retrieval)) |
| `cs410_rec/` | Recommendation methods, reasons, training and offline evaluation ([details](cs410_rec/README.md)) |
| `model/logreg.json` | Trained logistic regression (three weights) |
| `search_eval/` | Search queries, relevance labels, scoring script and results ([details](search_eval/README.md)) |
| `tests/` | Unit tests |

## Team

| Member | Contribution |
| --- | --- |
| Chenhao Xu | PENS preparation (time split, sampling, leakage checks); search index with BM25 and TF-IDF |
| Zhongjie Dai | Popularity, profile and logistic regression rankers; dwell-time weighting; reasons; training and offline evaluation; slides |
| Chengyu Yin | Web page and integration of all modules; search evaluation; documentation; tutorial video |
