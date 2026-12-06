import math
import random

from cs410_app.contracts import Article
from cs410_rec.data import Impression
from cs410_rec.features import candidate_features, training_rows
from cs410_rec.logreg import LogReg, fit, solve
from cs410_rec.metrics import mrr_at_k, ndcg_at_k, order
from cs410_rec.popularity import Popularity
from cs410_rec.profile import build_profile, category_shares, dwell_weight
from cs410_rec.recommender import Recommender
from cs410_rec.vectors import CachedVectors

VECTORS = {
    "s1": {"goal": 1.0},
    "s2": {"goal": 0.6, "team": 0.8},
    "t1": {"chip": 1.0},
    "t2": {"chip": 0.8, "team": 0.6},
    "empty": {},
}
ARTICLES = {
    nid: Article(nid, f"Title {nid}", "", category, "topic")
    for nid, category in (("s1", "sports"), ("s2", "sports"), ("t1", "tech"), ("t2", "tech"))
}


def fetch(ids):
    return {n: VECTORS[n] for n in ids if n in VECTORS}


def event(news_id, seconds=None):
    return {"news_id": news_id, "dwell_seconds": seconds, "exposure_time": "2019-07-01T09:00:00"}


def test_dwell_weight_range_and_missing_values():
    assert dwell_weight(None) == 1.0
    assert dwell_weight(-5) == 1.0
    assert dwell_weight(0) == 1.0
    assert math.isclose(dwell_weight(180), 2.0)
    assert dwell_weight(3600) == dwell_weight(180)
    assert dwell_weight(30) < dwell_weight(90)


def test_profile_is_unit_length_and_weights_longer_reads_more():
    history = [event("s1", 180), event("t1", 0)]
    profile, used = build_profile(history, CachedVectors(fetch), weighted=True)
    assert math.isclose(sum(v * v for v in profile.values()), 1.0)
    assert profile["goal"] > profile["chip"]
    assert [n for n, _ in used] == ["s1", "t1"]
    equal, _ = build_profile(history, CachedVectors(fetch), weighted=False)
    assert math.isclose(equal["goal"], equal["chip"])


def test_profile_skips_articles_without_vectors_and_handles_empty_history():
    assert build_profile([], CachedVectors(fetch)) == ({}, [])
    assert build_profile([event("empty"), event("unknown")], CachedVectors(fetch)) == ({}, [])


def test_category_shares_sum_to_one():
    shares = category_shares([event("s1", 180), event("s2", 180), event("t1", 0)], {"s1": "a", "s2": "a", "t1": "b"})
    assert math.isclose(sum(shares.values()), 1.0)
    assert shares["a"] > shares["b"]


def test_metrics_on_a_known_ranking():
    ranked = ["a", "b", "c", "d"]
    assert ndcg_at_k(ranked, {"a"}) == 1.0
    assert math.isclose(ndcg_at_k(ranked, {"c"}), 0.5)
    assert math.isclose(ndcg_at_k(ranked, {"a", "c"}), (1 + 0.5) / (1 + 1 / math.log2(3)))
    assert mrr_at_k(ranked, {"c", "d"}) == 1 / 3
    assert mrr_at_k(ranked, {"d"}, k=3) == 0.0


def test_order_is_deterministic_and_does_not_follow_id_order_on_ties():
    ids = [f"N{i}" for i in range(40)]
    first = order(ids, [0.0] * 40, "x")
    assert first == order(ids, [0.0] * 40, "x")
    assert first != ids and first != order(ids, [0.0] * 40, "y")
    assert order(["a", "b"], [1.0, 2.0]) == ["b", "a"]


def test_popularity_feature_is_comparable_across_window_sizes():
    early, late = Popularity(), Popularity()
    early.add({"a"})
    for _ in range(9):
        early.add(set())
    for _ in range(10):
        late.add({"a"})
    assert math.isclose(early.feature("a"), math.log1p(100.0))
    assert math.isclose(late.feature("a"), math.log1p(1000.0))
    assert Popularity().feature("a") == 0.0


def test_training_rows_never_see_their_own_or_later_clicks():
    def imp(identifier, time, clicked):
        return Impression(identifier, "u", time, (), ("a", "b"), frozenset(clicked))

    impressions = [imp("1", "t1", "a"), imp("2", "t2", "a"), imp("3", "t2", "a"), imp("4", "t3", "b")]
    rows, labels, final = training_rows(impressions, CachedVectors(fetch), {})
    popularity_of_a = [row[2] for row in rows[0::2]]
    assert popularity_of_a[0] == 0.0
    assert popularity_of_a[1] == popularity_of_a[2] > 0  # same time: neither sees the other
    assert labels == [1, 0, 1, 0, 1, 0, 0, 1]
    assert final.impressions == 4 and final.count("a") == 3


def test_candidate_features_ignore_history_free_user():
    rows = candidate_features(["s2"], [], CachedVectors(fetch), {"s2": "sports"}, Popularity())
    assert rows == [(0.0, 0.0, 0.0)]


def test_solve_linear_system():
    x = solve([[2.0, 1.0], [1.0, 3.0]], [3.0, 5.0])
    assert math.isclose(x[0], 0.8) and math.isclose(x[1], 1.4)


def test_logreg_learns_the_informative_feature_and_round_trips(tmp_path):
    rng = random.Random(0)
    rows, labels = [], []
    for _ in range(2000):
        signal, noise = rng.random(), rng.random()
        rows.append((signal, noise))
        labels.append(int(rng.random() < 1 / (1 + math.exp(-(8 * signal - 6)))))
    model = fit(rows, labels, ("signal", "noise"), l2=1.0)
    assert model.weights[0] > 1.0 and abs(model.weights[1]) < 0.3
    assert model.score((0.9, 0.5)) > model.score((0.1, 0.5))
    model.save(tmp_path / "m.json", note="x")
    assert LogReg.load(tmp_path / "m.json") == model


def recommender(model=None, popularity=None):
    return Recommender(ARTICLES, CachedVectors(fetch), popularity or Popularity(), model)


def test_profile_ranks_the_users_topic_first_with_a_reason_from_their_history():
    history = [event("s1", 120)]
    ranked = recommender().rank(["t2", "s2", "t1"], history, "profile")
    assert [item.news_id for item in ranked] == ["s2", "t2", "t1"]
    assert 'Similar to "Title s1"' in ranked[0].reason
    assert ranked[-1].reason is None


def test_ranking_keeps_every_candidate_and_falls_back_on_empty_history():
    popularity = Popularity()
    popularity.add({"t1"})
    popularity.add({"t1"})
    ranked = recommender(popularity=popularity).rank(["s1", "t1", "s2"], [], "profile")
    assert [item.news_id for item in ranked][0] == "t1"
    assert sorted(item.news_id for item in ranked) == ["s1", "s2", "t1"]
    assert ranked[0].reason == "Clicked 2 times by other readers"


def test_logreg_reason_names_the_strongest_grounded_feature():
    model = LogReg(("profile_cosine", "category_share", "popularity"),
                   (0.0, 0.0, 0.0), (1.0, 1.0, 1.0), (0.0, 5.0, 0.0), 0.0, 1.0)
    ranked = recommender(model).rank(["t1", "s2"], [event("s1", 60)], "logreg")
    assert ranked[0].news_id == "s2"
    assert ranked[0].reason.startswith("You often read sports news")


def test_equal_weight_and_dwell_weight_can_differ():
    history = [event("s1", 180), event("t1", 0)]
    rec = recommender()
    weighted = rec.scores(["s2", "t2"], history, "profile")
    equal = rec.scores(["s2", "t2"], history, "profile_equal")
    assert weighted[0] > weighted[1]
    assert equal[0] != weighted[0]
