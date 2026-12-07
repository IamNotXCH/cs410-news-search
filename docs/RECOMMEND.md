# 推荐排序与离线评估

从仓库根目录运行。需要先按 [PENS 数据说明](../cs410_data/README.md) 生成预处理数据，再按 [检索使用说明](SEARCH.md) 建好索引（文章向量来自这个索引）。只用 Python 标准库。

本文的命令把预处理数据放在 `data/prepared/`，索引放在 `data/index/news-index.sqlite`。`data/` 已被 gitignore，不会提交。数据说明里默认的输出目录是 `cs410_data/prepared/`，两者等价，只要把实际路径传给 `--data-dir` 即可。真实数据不随仓库提供，没有它时哪些功能可用见下文"没有真实数据时"。

```bash
# 在训练段拟合逻辑回归，在调参段选正则强度，保存模型
python3 -m cs410_rec.train \
  --data-dir data/prepared --index data/index/news-index.sqlite --out model/logreg.json

# 评估随机参照和四种排序；模型冻结后再对 --split test 运行
python3 -m cs410_rec.evaluate \
  --data-dir data/prepared --index data/index/news-index.sqlite \
  --split tune --model model/logreg.json --out data/results/tune.json
```

`evaluate` 不带 `--model` 时不评估逻辑回归。在同一份数据和索引上重跑 `train` 会得到完全相同的模型，`evaluate` 的数字也完全相同。真实数据上 `train` 约 1 分钟，`evaluate` 约 20 秒。

## 三种排序

| 方法 | 排序依据 |
| --- | --- |
| `popularity` | 文章在训练段被点击的次数。 |
| `profile` | 候选与用户画像的余弦相似度。画像是最近 30 条历史点击的 TF-IDF 向量按停留时长加权的平均。 |
| `logreg` | 逻辑回归，输入三个特征：画像余弦相似度、候选类别在历史里的加权占比、候选的训练集热门度。 |

停留时长权重为 `1 + log1p(min(t, 180)) / log1p(180)`，范围 1 到 2。时长缺失或无效时为 1。评估时另有 `profile_equal`，它是所有点击权重为 1 的画像，用来和 `profile` 对照。

没有可用历史时（历史为空，或历史文章都没有向量），`profile` 和 `profile_equal` 改用热门度排序，并按热门度给出理由。

## 评估口径

- 每条展示单独排序，保留全部候选，计算 NDCG@10 和 MRR@10，再对展示取平均。
- 得分相同的候选用固定哈希打破平局，不按 ID 顺序，避免热门度这类大量得分为 0 的方法受 ID 编号影响。
- 排序只用当次展示之前的历史。标签文件里的点击和 `dwell_seconds` 只用于训练监督和计算指标。
- 热门度只统计训练段。逻辑回归的训练行只统计该行之前的训练展示，同一时刻的展示互相看不到。调参和最终评估使用整个训练段的统计。
- 热门度特征是每千次展示的点击数取对数。除以已见展示数后，训练行（只见到更早的展示）和评估展示（见到整个训练段）的取值范围才可比。
- `evaluate` 输出展示数、候选数、点击数、空历史展示数和没有向量的文章数。`dwell_weighted_minus_equal` 给出 `profile` 减 `profile_equal` 的逐展示差值均值和标准误，用来判断停留时长有没有帮助。`logreg_minus_profile` 以同样方式比较逻辑回归和画像。
- `random` 是参照行：所有候选得分相同，顺序完全由上面的哈希平局规则决定。

## 训练

逻辑回归用牛顿法在 CPU 上拟合，特征先标准化，岭惩罚 `l2` 对三个权重一视同仁，截距不惩罚。`train` 对每个 `l2`（默认 0.1 到 10000）拟合一次，用调参段 NDCG@10 选最好的一个，保存为 JSON。训练过程不使用测试段。

## 给 C 的接口

```python
from cs410_rec.recommender import Recommender

recommender = Recommender(articles, vectors, popularity, model)
recommender.rank(candidate_ids, history, "profile")
# -> [RankedItem(news_id, score, reason), ...] 全部候选，最好的在前
```

- `articles` 是 `{news_id: Article}`。
- `vectors` 是 `ids -> {news_id: vector}` 的函数，例如 `NewsIndex.article_vectors`，外面套一层 `CachedVectors` 缓存。
- `popularity` 来自 `cs410_rec.data.load_popularity(data_dir)`。目录里没有 `train_labels.jsonl` 时是空计数。
- `model` 来自 `LogReg.load("model/logreg.json")`。只用 `popularity` 和 `profile` 时可以不传。
- `method` 取 `"popularity"`、`"profile"`、`"logreg"`，与 `cs410_app/contracts.py` 的约定一致。`"profile_equal"` 只用于评估对照，页面不需要。
- 每个候选都会返回，不会丢弃。`history` 是 `[{"news_id", "dwell_seconds", ...}]`，`dwell_seconds` 可以是 `None`。

**分数只用于同一次调用内排序，不要拿来比较不同方法，也不要直接显示给用户。** 三种方法的分数含义不同：热门度是点击次数，画像是余弦相似度（0 到 1），逻辑回归是 logit（可以为负数）。`search.py` 只用排名做融合，所以不受影响。

`reason` 只在有依据时给出，否则为 `None`，页面要能处理空值。规则见下面的"推荐理由"。

### 接入网页

**目前还没有接入，页面上三种推荐方法仍显示为 "not connected"，结果是占位。** 接入由 C 在 `cs410_app/wiring.py` 里完成，只需要加两处：

```python
from cs410_rec.service import make_rank          # 文件开头的 import 里

# 在 build() 里，建好索引之后、return App(...) 之前：
RANK.update(make_rank(articles, Path(index_directory.name) / "articles.sqlite", data_dir))
```

`make_rank` 返回 `{方法名: rank 函数}`，`RANK` 注册后 `App.connected` 就会变为真。它做了这些事：

- `popularity` 和 `profile` 总是可用；`logreg` 在 `model/logreg.json` 存在时可用，文件缺失时不注册，页面照旧显示它未接入。
- 文章向量通过 `NewsIndex.article_vectors` 取，每次调用单独打开 SQLite 连接，因为页面会在多个线程里运行。
- 热门度从 `data_dir` 里的 `train_labels.jsonl` 读取，没有这个文件（如演示数据）时为空计数。
- 只保留排名上升的结果的理由，见下一节。

接入后，`tests/test_search.py` 里有 2 个测试需要同步更新（我在模拟接线后运行这 13 个测试得到的结果，其余 11 个不受影响）：

- `test_retrieval_is_connected_and_accepts_an_override` 里的 `assert not app.connected("logreg")`：接入后逻辑回归是已接入状态。
- `test_shell_puts_the_users_usual_categories_first`：它通过 `app.rank` 测占位 shell，接入后 `app.rank` 走真实推荐，应改为 `app.shell.rank(...)`。

## 推荐理由

每条理由必须有依据，没有就不写。依据由 `cs410_rec/recommender.py` 顶部的常量控制：

| 理由 | 触发条件 | 句式 |
| --- | --- | --- |
| 内容相似 | 候选与用户读过的最相似一篇，余弦相似度 ≥ `SIMILARITY_MIN`（0.10） | `Similar to "<那篇的标题>", which you read` |
| 类别 | 候选所属类别占用户最近点击的 ≥ 20%，且至少 3 篇；`news` 类别除外 | `8 of your last 20 articles were in Sports`；全部都是该类别时为 `All 5 of your recent articles were in Sports` |
| 热门 | 训练段中该文章被点击 ≥ 2 次 | `Clicked 11 times by other readers` |

- 类别名使用显示名（`foodanddrink` 显示为 Food & Drink，`tv` 显示为 TV 等），不直接拼原始标签。
- `news` 是兜底分类，约占三分之一的文章，说"你常读 news"没有信息量，所以不作为类别理由。这也避免了 "news news" 这样的句子。
- `profile` 先试内容相似，再试类别；`popularity` 只试热门。`logreg` 按各特征对该候选得分的推高程度从大到小依次尝试，取第一条满足条件的。
- 0.10 的阈值是看过真实搜索结果后定的：用 11 个演示用户和 20 个查询（220 次搜索、2200 条结果）检查，阈值 0.15 会让约 70% 排名上升的结果没有理由，0.10 则让约 74% 有理由。余弦相似度整体偏低（评估候选的中位数约 0.11），所以不能用直觉里的 0.5。

**只有排名上升的结果才显示理由。** 理由说明的是"这条为什么被提前"，所以排名下降或不变的结果不带理由。`rank` 本身不知道最终名次，因此由 `cs410_rec/service.py` 的 `explain_rises_only` 完成：它调用页面自己的 `fuse_ranks` 算出融合后的名次，只保留名次比相关度名次靠前的结果的理由。用的是同一个融合函数，所以页面的融合权重以后改了，这里不会不一致。前提是候选按关键词相关度顺序传入，`search.py` 就是这样调用的。

按上面 220 次搜索的实测（`k = 10`，演示用户，真实数据，模拟接线后经由 `search()` 得到）：

| 方法 | 排名上升 | 排名下降 | 不变 | 上升的结果中有理由 | 全部结果中有理由 |
| --- | ---: | ---: | ---: | ---: | ---: |
| `profile` | 28% | 31% | 40% | 74% | 21% |
| `logreg` | 30% | 30% | 40% | 76% | 23% |
| `popularity` | 33% | 36% | 32% | 20% | 6% |

下降和不变的结果有理由的比例为 0。`popularity` 的理由很少，因为大多数文章在训练样本里被点击不到 2 次。上升但没有足够依据的结果只显示 ▲，不写理由。

## 没有真实数据时

仓库只带虚构的演示数据，不含 PENS 的新闻和点击记录。没有真实数据时：

| 功能 | 是否可用 |
| --- | --- |
| `profile`、`logreg` 排序和理由 | 可用。`model/logreg.json` 随仓库提供，只含三个权重和标准化参数，不依赖真实数据。热门度特征在演示数据上恒为 0，对所有候选相同，不影响排序。 |
| `popularity` 排序 | 不可用。没有训练标签就没有点击次数，所有分数都是 0，顺序由哈希平局规则决定。 |
| `train`、`evaluate` | 不可用，需要真实的 `*_inputs.jsonl`、`*_labels.jsonl` 和 `articles.jsonl`。 |

用真实数据运行网页时，`--data-dir` 指向的目录需要同时包含 `articles.jsonl`、`*_inputs.jsonl` 和 `train_labels.jsonl`，热门度才有意义。启动时页面要为全部文章建索引，真实数据约需 30 秒。

## 结果

数据为 `docs/DATA_RUN.md` 中的样本：训练 5,000 条展示，调参和最终评估各 1,000 条。每条展示约 30 个候选，点击率约 6%。三个切分都没有空历史展示，历史停留时长也没有缺失。逻辑回归在训练段拟合，`l2` 在调参段选取，模型冻结后在测试段只评估了一次。保存的模型在 `model/logreg.json`。

| 方法 | 调参 NDCG@10 | 调参 MRR@10 | 测试 NDCG@10 | 测试 MRR@10 |
| --- | ---: | ---: | ---: | ---: |
| 随机（参照） | 0.2022 | 0.1677 | 0.2149 | 0.1786 |
| 热门度 | 0.2083 | 0.1783 | 0.2157 | 0.1801 |
| TF-IDF 画像，点击等权 | 0.2574 | 0.2292 | 0.2891 | 0.2601 |
| TF-IDF 画像，停留时长加权 | 0.2580 | 0.2289 | 0.2892 | 0.2613 |
| 逻辑回归 | 0.2814 | 0.2507 | 0.3102 | 0.2831 |

配对差值（逐展示相减后取平均，括号内为标准误），测试段：

- 停留时长加权减去点击等权：NDCG@10 +0.0001（0.0012），MRR@10 +0.0012（0.0014）。在这批数据上看不出停留时长带来改善。
- 逻辑回归减去画像：NDCG@10 +0.0210（0.0062），MRR@10 +0.0218（0.0074）。调参段的差值与此相近。

读结果时注意：

- 热门度只统计训练样本里的 5,000 条展示，大部分候选文章从没出现过，得分都是 0，所以它与随机接近。
- 调参段上六个 `l2` 的 NDCG@10 相差不到 0.001，最终选的 `l2=1000` 与其他取值没有实质区别。
- 数据里没有空历史展示，所以空历史回退只有单元测试覆盖，没有评估指标。

## 变更记录（推荐理由）

- `cs410_rec/recommender.py`：理由加了阈值和上面的句式，增加类别显示名和 `news` 类别的排除。排序分数、模型和评估指标都没有变化，不需要重新训练，测试集结果与上文表格一致。
- `cs410_rec/profile.py`：增加 `category_counts`，类别理由里的数字用的是点击篇数。
- `cs410_rec/service.py`（新增）：`make_rank` 和 `explain_rises_only`，把推荐接到页面所需的全部逻辑都放在 `cs410_rec` 里。
- `tests/test_rec.py`：新增各条理由规则、"只有上升的结果保留理由"和 `make_rank` 的测试。

没有修改 `cs410_app/`、`app.py`、`tests/test_search.py` 和 `README.md`。
