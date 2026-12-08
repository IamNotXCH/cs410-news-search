# BM25 和 TF-IDF 检索

从仓库根目录运行。需要 Python 3.8+，以及 Python 的 SQLite 模块启用了 FTS5。在仓库内跑完 README 中的样例流程后，可把下面的输入换成 `cs410_data/prepared-smoke/articles.jsonl`。如果使用本机项目之前生成的真实样本，也可用 `../cs410_data/prepared/articles.jsonl`。这些索引文件保存在本地的 `data/`。

```bash
python3 -m cs410_search.index build \
  --articles cs410_data/prepared/articles.jsonl --index data/news-index.sqlite
python3 -m cs410_search.index search \
  --index data/news-index.sqlite --query "women's world cup soccer" --method bm25 --top-k 5
python3 -m cs410_search.index search \
  --index data/news-index.sqlite --query "women's world cup soccer" --method tfidf --top-k 5
```

索引包含预处理样本所需的新闻。想更换语料时指定一个新的索引路径，再让应用使用新索引。索引内含新闻正文，按 PENS 数据的本地处理方式保存。

## A 给 B 和 C 的接口

```python
from cs410_search.index import NewsIndex

with NewsIndex("data/news-index.sqlite") as index:
    results = index.retrieve("world cup soccer", k=20, method="bm25")
    # Use a list of actual history and candidate IDs from one or more impressions.
    vectors = index.article_vectors(history_ids + candidate_ids)
    articles = [index.article(hit["news_id"]) for hit in results]
```

- `retrieve` 返回按分数降序排列的 `{"news_id": str, "score": float}` 列表。相同分数按文章 ID 排序。空查询或没有匹配时返回空列表。
- `article_vectors` 返回 `{news_id: {term: weight}}`，每篇非空文章的向量已做 L2 归一化。给定同一索引，历史文章与候选文章共享词表。未知 ID 不在结果中，文章无词时其向量为空。
- `article` 返回 ID、标题、正文、类别和话题，未知 ID 返回 `None`。C 可以取正文前几句作为展示摘要。B 可在每批展示间缓存重复出现的文章向量。
- 排序评估使用 PENS 每次展示给出的候选。网页关键词搜索使用 `retrieve` 获取候选，再由个性化模块重排。

## 两种搜索方法

BM25 使用 SQLite FTS5 对标题和正文建立倒排索引。标题权重为 2，正文为 1。TF-IDF 合并标题和正文计数，使用对数词频和带平滑的 IDF，以余弦相似度排序。两种方法都从同一份文章语料建索引，分数各自用于排序。搜索评估时用相同的人工标注查询比较两种方法的 NDCG@5。

计算公式、参数和评估结果见[英文报告的 Keyword Retrieval 部分](REPORT_DATA_PREPARATION.md#keyword-retrieval)。
