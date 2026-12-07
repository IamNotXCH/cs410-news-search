# CS 410 Final Project: Speaker Script (English)

**Explainable Personalized News Search** · Chenhao Xu, Zhongjie Dai, Chengyu Yin

13 slides, about 1 minute each (roughly 13 minutes). Numbers match the slides and the repository's result files. Text in *italics* is a stage direction, not something to read out.

---

## Slide 1 · Title

Hi everyone. Our project is an explainable, personalized news search tool.

The picture on the right is a miniature of the final page. A user searches for a keyword and sees ordinary search results. Then they pick a reader, and the system moves some results up, marked with a ▲, and tells the reader why.

I'll go through where the data comes from, how the system is designed, which methods we used, how we evaluated them, what we found, and then we'll look at the page itself.

---

## Slide 2 · What the system does

The system does three things.

First, **search**. The user types a keyword, and BM25 ranks news articles by how well their title and body match. This is just an ordinary search engine, and every reader sees this order first.

Second, **personalize**. We pick a reader, which is an anonymous user from our dataset, and rerank the same results using that person's reading history: which articles they clicked, and how long they stayed on each one. If a reader has no history, the BM25 order simply stays.

Third, **explain**. A result that moves up gets a ▲ marker and a one-line reason, such as "similar to an article you read". We only reorder results and never remove them, so personalization can't hide what the user searched for.

At the bottom: we use the PENS dataset because it contains real reading histories and dwell times, so we can measure personalization offline instead of guessing. PENS has no search queries, so we evaluate the search side separately, with queries we wrote ourselves.

---

## Slide 3 · System architecture

Here is the architecture, five modules from left to right.

**One, data preparation.** It samples from the raw PENS files and writes JSONL files. **Two, the search index.** All 20,439 articles go into one SQLite file, and both BM25 and TF-IDF read from it. **Three, retrieve.** It takes a keyword query and returns the top articles with a relevance score. **Four, rank.** Given those same articles and one reader's history, it produces a personalized score. **Five, fuse and show.** It merges the two rankings, adds the ▲ and ▼ markers and the reasons, and draws the Streamlit page.

At the bottom left, offline evaluation reuses the same prepared data and index to measure ranking quality. At the bottom right: `retrieve` and `rank` were agreed on as fixed interfaces on day one, so the three of us could build data, recommendation and the web page in parallel and plug them together.

---

## Slide 4 · Data

*Left side first.* PENS is a news-reading log released by Microsoft. One **impression** is the list of about 30 articles shown to one user at one moment, with a label for each article: clicked or not. Each user also has a history of earlier clicks, and how many seconds they stayed on each article.

Our preparation script follows three rules. We **split by time, not at random**, so later days are never used to train for earlier ones. We **sample whole impressions** with a fixed seed, 410, and keep every candidate, so our metrics are computed on real shown lists. And we **prevent leakage**: a ranking may only use history from before the impression. The current click and its dwell time live only in the label files.

*Table.* Training uses June 14 to 30. We sampled 5,000 impressions out of 308,883, and use them to fit the models. The tuning split is July 1 to 4, with 1,000 sampled out of 91,117, and we use it to choose the regularization strength. The test split is July 5 to 12, 1,000 out of 100,000, and we run it once at the end.

*Callouts.* The corpus has 20,439 articles, and no candidate is missing from the article table. We deliver 7,000 impressions in total, and keep up to 30 history clicks per impression.

---

## Slide 5 · Search: BM25 and TF-IDF

We implemented two search methods over the same corpus.

**BM25** scores an article by how often the query words appear in it, but repeats have diminishing returns, and there's a correction so long articles aren't favored. We use SQLite's FTS5 index, and we index title and body separately: a title match counts double, a body match counts once. BM25 is the default on the web page.

**TF-IDF** turns every article into a weighted word vector. Words that are rare in the corpus get a high weight, which is the IDF part, and repeated words get a log-scaled weight, which is the TF part. Articles are ranked by cosine similarity to the query. Title and body are merged, with no title boost. We also reuse these vectors later to build user profiles.

Both methods sit behind the same call, `retrieve(query, k, method)`. Having two methods lets us measure which one ranks better on the same labeled queries.

---

## Slide 6 · Recommendation methods

For personalization we implemented three ways to score articles for one reader.

**Popularity** is the baseline. It ranks an article by how many times it was clicked in the training split. It ignores who is reading, so it shows what a personal signal has to beat.

**The TF-IDF user profile** averages the TF-IDF vectors of the reader's last 30 clicked articles, weighting each one by reading time, and then ranks candidates by cosine similarity to that profile.

**Logistic regression** learns from past clicks, using three features: the profile similarity, the share of the reader's clicks that fall in the candidate's category, and log popularity. The regularization strength was chosen on the tuning split.

On the right is the dwell-time weight. Each history click gets a weight between 1 and 2 based on how long the reader stayed, capped at 180 seconds so one very long stay can't dominate. The formula is on the slide, and the curve shows how the weight rises quickly at first and then flattens.

---

## Slide 7 · Fusion and reasons

Now, how do we combine search and recommendation? Each retrieved article has a rank from BM25 and a rank from the recommender. The final score is **0.7 times the relevance rank plus 0.3 times the recommendation rank**, and lower is better. The 0.7 favors what was searched, so personalization nudges the order instead of overriding it.

In the example, article B is second by relevance but first by the recommender. Its score is 1.7, against 2.2 for A and 2.7 for C, so B moves up one place.

On the right are the three kinds of reasons. **Content similarity**: the article is close, with cosine at least 0.10, to one the reader read. **Category**: the article's category covers at least 20% of recent clicks, and at least three articles. **Popularity**: other readers clicked it at least twice in the training split.

Two rules matter. A reason is shown only on results that moved up, and only when the evidence exists. The 0.10 threshold came from inspecting 220 searches, because similarity between candidates and readers is low in general, with a median around 0.11.

---

## Slide 8 · How we evaluate

We run two separate experiments.

**Recommendation** is evaluated offline on PENS. We use 1,000 held-out test impressions, with 31,240 candidates and 1,875 clicks, about 6%. For each impression, we rank all candidates using only the history from before it, and compare the ranking with what was actually clicked. Our main metric is NDCG@10, with MRR@10 as a second one, averaged over impressions. A random order is the reference, and when we compare two methods we report paired differences with standard errors.

**Search** is evaluated manually, because PENS has no search queries. We wrote 10 queries, each with a one-sentence intent that defines what counts as relevant. We pooled the top 5 results of BM25 and TF-IDF, removed duplicates, and shuffled them so the person grading couldn't tell which method found which article. Then we graded 85 articles as 0, 1 or 2, and computed NDCG@5 for both methods.

Two quick definitions. **NDCG** rewards putting relevant items near the top, and 1.0 is a perfect order. **MRR** is one divided by the rank of the first clicked article, so it asks how fast a reader finds something they want.

---

## Slide 9 · Recommendation results

This chart shows NDCG@10 in dark blue and MRR@10 in orange for five orderings on the 1,000 test impressions.

A random order gets 0.215, and popularity is almost identical at 0.216. That's because we only use 5,000 training impressions to count clicks, so most candidate articles have zero clicks. The two profile methods reach 0.289, and logistic regression reaches 0.310. Compared with random, that's roughly 35% to 44% higher.

Three takeaways on the right. First, logistic regression beats the profile by 0.021 NDCG, with a standard error of 0.006. That's about 3.4 standard errors, so it's unlikely to be noise. Second, dwell-time weighting makes almost no difference: plus 0.0001, with a standard error of 0.0012. On this data, reading time did not help. Third, popularity is basically random, for the reason I just gave.

---

## Slide 10 · Search results

Here is NDCG@5 for each of the 10 queries, BM25 in dark blue and TF-IDF in orange.

On average, BM25 scores 0.943 and TF-IDF scores 0.753. In the top five results, BM25 returns 4.9 relevant articles on average, against 4.2 for TF-IDF.

BM25 wins on seven queries, ties on two, and loses on only one, "women's world cup". The biggest gaps are "electric cars", 0.84 against 0.22, and "heart attack symptoms", 0.98 against 0.55. A likely reason is that BM25 boosts title matches and corrects for article length, while our TF-IDF does neither. This is a small evaluation with 10 queries, which is why the web page uses BM25 by default.

---

## Slide 11 · Demo: with and without personalization

*Switch to the live page if possible; otherwise use this slide.*

Let's look at the page. The query is "game". On the left is plain BM25, which every reader sees: College World Series first, the MLB All-Star article second.

On the right is the same query for reader U100145, who has read 30 articles, mostly sports. The All-Star article moves to first place, with a ▲1 next to its title. The green line underneath is the reason: it's similar to an NBA Draft article this reader has read. The College World Series article drops one place, marked ▼1, and shows no reason, because reasons only explain why something moved up. The reader's full history is shown in the sidebar of the page.

---

## Slide 12 · Demo: compare mode, article page, running it

On the left is compare mode, under Advanced in the sidebar. It shows the BM25 order and the personalized order side by side, so you can see exactly what moved and why.

On the top right is the article page that opens when you click a result. "Back to results" returns to the same search, and the query and settings live in the URL, so you can share a link to an exact search. The sidebar also lets you choose the demo reader, the search method, the recommendation method and the number of results.

To run it, install the requirements, run `streamlit run app.py`, and open localhost:8501.

---

## Slide 13 · Team

Finally, who built what.

**Chenhao Xu** did data and search: the PENS preprocessing script, with the time split, seeded sampling, alignment of history and dwell time, and leakage checks, plus the BM25 index and TF-IDF vectors behind `retrieve`.

**Zhongjie Dai** did recommendation and evaluation: the three rankers, dwell-time weighting, the reason generator, and the training and offline evaluation scripts, including the NDCG@10 and MRR@10 results and the dwell-weight comparison.

**Chengyu Yin** did the interface, the search evaluation and the tutorial: the Streamlit page, the manual relevance labels, integration of all modules, the README, and the tutorial video.

Some work was shared: Chenhao and Chengyu wrote and graded the search queries together, Chenhao and Zhongjie each wrote an implementation note that Chengyu merged, and we all walked through the demo together before submission.

Thank you. We're happy to take questions.

---

## Likely questions (short answers)

- **Why not tune the 0.7 fusion weight?** It was fixed in advance to favor the query. We did not tune it, and we did not evaluate end-to-end personalized search; recommendation and search were evaluated separately.
- **Why did dwell time not help?** On this sample, the weighted and equal-weight profiles differ by 0.0001 NDCG. We can't say whether the signal is weak or the 5,000-impression training sample is too small to show it.
- **Why is popularity close to random?** Only 5,000 training impressions are counted, so most candidates have no clicks and their ties are broken by a fixed hash.
- **Why only 10 search queries?** PENS has no query log, so queries and relevance labels were written by hand; the result is a small-sample check, not a benchmark.
- **What happens with no reading history?** The page keeps the BM25 order. This path is covered by unit tests; no evaluation impression had an empty history.
