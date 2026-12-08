# CS 410 Personalized News Search

This repository contains the PENS preprocessing pipeline, BM25 and TF-IDF search, three recommendation methods with offline evaluation, and a search page that combines them.

- [Team handover](docs/HANDOVER.md)
- [Delivery plan](docs/DELIVERY_PLAN.md)
- [PENS setup and output schema](cs410_data/README.md)
- [Data preparation and keyword retrieval report sections](docs/REPORT_DATA_PREPARATION.md)
- [Build the search index and use the retrieval API](docs/SEARCH.md)
- [Ranking methods and offline evaluation](docs/RECOMMEND.md)

For a smoke test with the bundled [fictional articles and click histories](cs410_data/fixture/):

```bash
python3 cs410_data/prepare_pens.py --data-dir cs410_data/fixture \
  --out-dir cs410_data/prepared-smoke --tune-from 2019-07-01 --test-from 2019-07-05
```

The [official PENS page](https://msnews.github.io/pens.html) provides research-use access. Section 2(a) of the [Microsoft Research license](https://github.com/msnews/MIND/blob/master/MSR%20License_Data.pdf) restricts redistribution. This repository includes a [machine-readable run summary](docs/pens-run-summary.json) of the full preprocessing run. After obtaining the source files, follow the data setup instructions to reproduce the sample locally.

## Web page

```bash
pip install -r requirements.txt
streamlit run app.py
```

The page opens at http://localhost:8501 and uses the PENS sample in
`cs410_data/prepared/`. PENS may not be redistributed, so the repository does not
include it. Get it in one of these ways:

1. **Course staff:** download the prepared data from the Google Drive link in our
   project submission and unzip it into `cs410_data/`, so that
   `cs410_data/prepared/` exists.
2. **From the original PENS files:** get `news.tsv`, `train.tsv` and `valid.tsv`
   from the [PENS page](https://msnews.github.io/pens.html), put them in
   `data/PENS/`, and run the command below. The fixed seed draws the same sample
   we used; compare `cs410_data/prepared/summary.json` with
   [our run summary](docs/pens-run-summary.json).

   ```bash
   python cs410_data/prepare_pens.py --data-dir data/PENS \
     --out-dir cs410_data/prepared --tune-from 2019-07-01 --test-from 2019-07-05
   ```

Without the data, start the page with the small fictional example set shipped in
`cs410_app/demo/`:

```bash
streamlit run app.py -- --example
```

Type a keyword and pick a demo user in the sidebar: the same results are
reranked by that user's reading history (choose **None** for plain keyword search),
**▲ n** marks a result that moved up, and the line under it says why; results that moved down show none.
**Advanced → Compare with unpersonalized results** shows both orders side by side.
Click a result to read the full article; **← Back to results** or the browser's
back button returns to the same results. The query and settings are kept in the
URL, so a link such as `?q=injury&user=U_SPORTS` (example data) reopens that exact search.

Personalized order combines each result's relevance rank and recommendation
rank as `0.7 × relevance rank + 0.3 × recommendation rank` (lower is better).
The first start on a collection builds a SQLite search index under `data/index/`
(about 15 seconds for the PENS sample); later starts reuse it. The page calls `retrieve(query, k, method)` and
`rank(candidates, history, method)` as described in `cs410_app/contracts.py`.
`cs410_app/wiring.py` connects both to the page: search uses `cs410_search`, and
recommendation uses `cs410_rec` with the bundled `model/logreg.json`.
Tests: `python -m pytest`.
