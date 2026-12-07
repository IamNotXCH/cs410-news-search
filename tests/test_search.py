from cs410_app.contracts import RankedItem, SearchHit
from cs410_app.data import DEMO_DATA_DIR
from cs410_app.search import fuse_ranks, search
from cs410_app.wiring import build

app = build(DEMO_DATA_DIR)
USERS = {user.user_id: user for user in app.users}


def run(query, **kwargs):
    return search(query, retrieve=app.retrieve, rank=app.rank, articles=app.articles, **kwargs)


def test_fuse_ranks_keeps_relevance_order_when_rankings_agree():
    hits = [SearchHit("a", 3.0), SearchHit("b", 2.0), SearchHit("c", 1.0)]
    ranked = [RankedItem("a", 0.9), RankedItem("b", 0.5), RankedItem("c", 0.1)]
    assert [hit.news_id for hit, *_ in fuse_ranks(hits, ranked)] == ["a", "b", "c"]


def test_fuse_ranks_lets_strong_preference_move_a_result_up():
    hits = [SearchHit(x, 1.0) for x in "abcd"]
    ranked = [RankedItem("d", 1.0), RankedItem("a", 0.5), RankedItem("b", 0.4), RankedItem("c", 0.3)]
    order = [hit.news_id for hit, *_ in fuse_ranks(hits, ranked)]
    assert order.index("d") < 3


def test_fuse_ranks_puts_unranked_hits_last_on_recommendation_side():
    rows = fuse_ranks([SearchHit("a", 2.0), SearchHit("b", 1.0)], [RankedItem("b", 1.0)])
    assert {hit.news_id: rec_rank for hit, _, _, rec_rank in rows} == {"b": 1, "a": 2}


def test_search_accepts_plain_tuples_from_modules():
    response = search(
        "x",
        retrieve=lambda q, k, m: [("N10001", 2.0), ("N10002", 1.0)],
        rank=lambda c, h, m: [("N10002", 0.9, "because"), ("N10001", 0.1, None)],
        articles=app.articles,
        history=[{"news_id": "N10005", "dwell_seconds": 10}],
        personalize=True,
    )
    assert response.personalized
    assert {r.article.news_id: r.reason for r in response.results}["N10002"] == "because"


def test_plain_search_returns_relevance_order():
    response = run("injury")
    assert not response.personalized
    assert [r.rank for r in response.results] == list(range(1, len(response.results) + 1))
    assert all(r.moved == 0 for r in response.results)


def test_both_search_methods_find_matches():
    for method in ("bm25", "tfidf"):
        assert run("interest rates", search_method=method).results


def test_no_match_returns_empty_results():
    assert run("zzzz qqqq").results == []


def test_personalized_search_reranks_the_same_results_and_explains():
    response = run("game", history=USERS["U_SPORTS"].history, personalize=True)
    assert response.personalized
    assert any(r.reason for r in response.results)
    assert sorted(r.article.news_id for r in response.results) == sorted(
        r.article.news_id for r in run("game").results
    )


def test_empty_history_falls_back_with_notice():
    response = run("game", history=USERS["U_NEW"].history, personalize=True)
    assert not response.personalized
    assert response.notice


def test_missing_dwell_time_is_accepted():
    history = [{"news_id": "N10001", "dwell_seconds": None, "exposure_time": "2019-07-01T09:00:00"}]
    assert run("game", history=history, personalize=True).personalized


def test_demo_users_include_one_without_history():
    assert sum(1 for user in app.users if not user.history) == 1


def test_shell_puts_the_users_usual_categories_first():
    history = [{"news_id": "N10001", "dwell_seconds": 30}, {"news_id": "N10004", "dwell_seconds": 30}]
    ranked = app.shell.rank(["N10006", "N10003"], history, "profile")
    assert [item.news_id for item in ranked] == ["N10003", "N10006"]
    assert ranked[0].reason == "You often read sports news"


def test_all_methods_are_connected_and_accept_an_override(monkeypatch):
    from cs410_app import wiring

    for method in ("bm25", "tfidf", "popularity", "profile", "logreg"):
        assert app.connected(method)
    assert not app.connected("unknown")
    monkeypatch.setitem(wiring.SEARCH, "bm25", lambda q, k, m: [("N10017", 1.0)])
    assert app.connected("bm25")
    assert [r.article.news_id for r in run("anything").results] == ["N10017"]


def test_personalized_reasons_come_from_the_recommender():
    for method in ("profile", "logreg"):
        response = run("game", history=USERS["U_SPORTS"].history, personalize=True, rec_method=method)
        assert response.personalized
        assert any(r.reason for r in response.results)


def test_search_index_is_reused_until_the_articles_change(tmp_path):
    from cs410_app.wiring import index_for

    articles = tmp_path / "articles.jsonl"
    articles.write_bytes((DEMO_DATA_DIR / "articles.jsonl").read_bytes())
    first = index_for(articles, tmp_path / "index")
    assert index_for(articles, tmp_path / "index") == first
    lines = articles.read_text(encoding="utf-8").splitlines(keepends=True)
    articles.write_text("".join(lines[:5]), encoding="utf-8")
    second = index_for(articles, tmp_path / "index")
    assert second != first and second.exists() and not first.exists()
