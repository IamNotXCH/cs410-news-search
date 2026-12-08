# Data and Preprocessing

We used PENS, an English news dataset from Microsoft Research that contains article text and anonymized impression logs. An impression records which articles were shown to a reader and which of them were clicked. The logs also include earlier clicked articles, their exposure times, and reading durations. We used this history to build user profiles and the recorded candidate lists to evaluate recommendation. The same article collection supplied titles and body text for BM25 and TF-IDF retrieval. Since the PENS files used in this project do not contain keyword queries, we used a separate set of manually judged queries for search evaluation. [PENS dataset documentation](https://msnews.github.io/pens_data.html)

We partitioned the 500,000 source impressions by their start times, then sampled complete impressions within each period using a fixed seed of 410. We retained each valid impression’s full set of clicked and unclicked candidates so that all rankers could be evaluated on the same lists. We trained on the earliest period, selected model settings on the next period, and reserved the latest period for final evaluation.

| Split | Dates (2019) | Available impressions | Used impressions |
| --- | --- | ---: | ---: |
| Training | June 14–30 | 308,883 | 5,000 |
| Tuning | July 1–4 | 91,117 | 1,000 |
| Test | July 5–12 | 100,000 | 1,000 |

For each sampled impression, we aligned historical news IDs, exposure timestamps, and dwell times by position. We kept up to 30 history events with exposure times strictly earlier than the current impression. Historical dwell time served as a signal for weighting the user’s reading history. We stored the current impression’s clicks and post-click dwell times in a separate label file so that these outcomes were unavailable as ranking features. We joined candidate and history IDs to the news table, yielding **20,439 unique articles** for **7,000 impressions**. All referenced IDs resolved in the final sample. [Preprocessing run summary](pens-run-summary.json)

The offline experiment measures how well the models reorder the articles PENS actually logged for each impression. The results describe performance on this chronological sample, in which every retained impression had usable reading history. The sample therefore does not measure how the recommender performs for readers with no history.

# Keyword Retrieval

We indexed the titles and bodies of all 20,439 articles in SQLite FTS5. Both methods case fold and tokenize the query and article text. We use the inverted index to retrieve articles that contain at least one query term, then return the top $k$ by score.

**BM25.** We use SQLite FTS5's BM25 implementation with its default $k_1=1.2$ and $b=0.75$. We weight the title by 2 and the body by 1, so the effective frequency of a query term $t$ in article $d$ is $f(t,d)=2c_{\mathrm{title}}(t,d)+c_{\mathrm{body}}(t,d)$. The score combines inverse document frequency with a term frequency factor that saturates as terms repeat and normalizes for document length:

$$
\operatorname{BM25}(q,d)=
\sum_{t\in q}\operatorname{IDF}_{\mathrm{FTS5}}(t)
\frac{f(t,d)(k_1+1)}
{f(t,d)+k_1(1-b+b|d|/\overline{|d|})}.
$$

Here, $q$ is the set of distinct query terms, $|d|$ is the article length in tokens, and $\overline{|d|}$ is the average article length. SQLite returns the negative of this score, so we reverse its sign to expose higher scores for better matches. [SQLite FTS5 BM25 documentation](https://sqlite.org/fts5.html#the_bm25_function)

**TF-IDF.** We represent each article as a sparse vector whose term counts combine its title and body. For any query or article $x$, the weight of term $t$ is

$$
w(t,x)=(1+\ln c(t,x))\left(\ln\frac{N+1}{\mathrm{df}(t)+1}+1\right)
\quad \text{when } c(t,x)>0.
$$

Absent terms have weight zero. Here, $N$ is the number of indexed articles and $\mathrm{df}(t)$ is the number that contain the term. We rank by the cosine similarity between the query and article vectors. We also reuse the unit-normalized article vectors to build the recommendation profiles, where each historical article can be weighted by dwell time.

**Search evaluation.** For 10 authored queries, we pooled each method's top five results and graded the deduplicated pool on a 0–2 relevance scale without showing which method returned each item. Mean NDCG@5 was **0.943 for BM25** and **0.753 for TF-IDF**. BM25 performed better on this small query set. These scores measure keyword relevance and are reported separately from click-based recommendation results. [Search evaluation results](../search_eval/results.json)
