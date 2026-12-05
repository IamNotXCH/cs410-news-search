# CS 410 Personalized News Search

This repository contains the PENS preprocessing pipeline, the search web page, and the team handover. The BM25/TF-IDF retrieval and recommendation modules are planned in the delivery document; until they land, the page answers with simple placeholders and labels those results.

- [Team handover](docs/HANDOVER.md)
- [Delivery plan](docs/DELIVERY_PLAN.md)
- [PENS setup and output schema](cs410_data/README.md)

For a smoke test with fictional articles and click histories:

```bash
python3 cs410_data/make_fixture.py
python3 cs410_data/prepare_pens.py --data-dir data/fixture \
  --out-dir cs410_data/prepared-smoke --tune-from 2019-07-01 --test-from 2019-07-05
```

The [official PENS page](https://msnews.github.io/pens.html) provides research-use access. After obtaining the files, follow the data setup instructions to reproduce the sample locally.

## Web page

```bash
pip install -r requirements.txt
streamlit run app.py
```

The page opens at http://localhost:8501 with a small fictional demo set
(`cs410_app/demo/`). To use a local PENS sample prepared as above:

```bash
streamlit run app.py -- --data-dir cs410_data/prepared
```

Type a keyword, pick a demo user in the sidebar, and turn on **Personalize
results**: the same results are reranked by the user's reading history,
**▲ n** marks a result that moved up, and the line under it says why.
**Advanced → Compare with unpersonalized results** shows both orders side by side.

Personalized order combines each result's relevance rank and recommendation
rank as `0.7 × relevance rank + 0.3 × recommendation rank` (lower is better).
The page calls `retrieve(query, k, method)` and
`rank(candidates, history, method)` as described in `cs410_app/contracts.py`;
Each delivered method is registered in `SEARCH` or `RANK` in `cs410_app/wiring.py`; the page marks methods not registered there as not connected.
Tests: `python -m pytest`.
