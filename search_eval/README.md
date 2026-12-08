# search_eval: comparing BM25 and TF-IDF

PENS has click logs but no search queries, so keyword search is evaluated
separately from recommendation, on a small set of written queries with graded
relevance.

```bash
python -m search_eval.evaluate score   # NDCG@5 from labels.jsonl; writes results.json
python -m search_eval.evaluate pool    # the pooled articles to grade (data/search-eval/pool.jsonl)
```

Both read `cs410_data/prepared/` and use the same index as the page.

## Method

1. **Queries.** `queries.jsonl` holds 10 queries on different topics, each with
   a one-sentence intent that fixes what counts as relevant (for example,
   *hurricane*: hurricanes or tropical storms, their forecasts, landfall, damage and preparation).
2. **Pooling.** The top 5 results of BM25 and TF-IDF for each query are pooled
   and deduplicated (85 articles), then shuffled with a fixed seed, so the
   method behind each article is hidden during grading.
3. **Grading.** Each article is graded against the intent: 2 = mainly about it,
   1 = substantially touches it but is not the main subject, 0 = shares words
   only or is about something else. `labels.jsonl` holds query, article ID and
   grade only, no article text.
4. **Scoring.** NDCG@5 with gain `2^grade − 1`. The ideal ranking is built from
   all graded articles of the query, so both methods are scored against the
   same ideal. `score` refuses to run if a method returns an ungraded article.

## Results

| Query | BM25 | TF-IDF |
| --- | ---: | ---: |
| women's world cup | 0.903 | 1.000 |
| heart attack symptoms | 0.981 | 0.546 |
| trade war tariffs | 1.000 | 0.702 |
| hurricane | 0.903 | 0.774 |
| nba free agency | 1.000 | 0.684 |
| iran | 1.000 | 0.903 |
| measles outbreak | 1.000 | 1.000 |
| democratic debate | 1.000 | 1.000 |
| chicken recipes | 0.799 | 0.699 |
| electric cars | 0.844 | 0.222 |
| **Mean NDCG@5** | **0.943** | **0.753** |
| Relevant (grade ≥ 1) in top 5 | 4.9 | 4.2 |

BM25 is better on 7 queries, equal on 2 and worse on 1. Two likely causes:
BM25 weights title matches double, and its length normalization is milder than
cosine similarity, which favors very short articles. On "electric cars", the
TF-IDF top 5 are 8 to 68 words long, and the first is about "electric soccer
balls" in space; the BM25 top 5 are mostly full articles about electric or used cars.

This is a check on 10 queries, not a benchmark,
and it measures keyword relevance only: personalized order is not evaluated
here (see [cs410_rec/README.md](../cs410_rec/README.md#evaluation) for the
recommendation evaluation). The page uses BM25 by default.
