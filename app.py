"""Web page: keyword news search with optional personalized reranking.

The page keeps the query and settings in the URL, so clicking a result can open
it as its own page and the browser's back button returns to the same results.

Run with ``streamlit run app.py`` to use the prepared PENS sample in
``cs410_data/prepared/``, or ``streamlit run app.py -- --example`` for the small
fictional example set shipped with the repository.
"""

from __future__ import annotations

import argparse
import html
import re
from pathlib import Path
from urllib.parse import urlencode

import streamlit as st

from cs410_app.data import DEMO_DATA_DIR, PREPARED_DATA_DIR
from cs410_app.search import Result, SearchResponse, search
from cs410_app.wiring import App, build
from cs410_rec.recommender import CATEGORY_NAMES

SEARCH_METHOD_LABELS = {"bm25": "BM25", "tfidf": "TF-IDF"}
REC_METHOD_LABELS = {
    "profile": "TF-IDF user profile",
    "logreg": "Logistic regression",
    "popularity": "Popularity",
}
EXAMPLE_QUERIES = ["basketball game", "injury", "interest rates", "AI", "heart health"]
SNIPPET_CHARS = 220

st.set_page_config(page_title="Personalized News Search", page_icon="📰", layout="wide")

st.markdown(
    """
    <style>
    .result { display: block; padding: 0.9rem 1rem; margin-bottom: 0.7rem; border-radius: 0.5rem;
              border: 1px solid rgba(128,128,128,0.25); color: inherit !important;
              text-decoration: none !important; transition: border-color 0.15s, background 0.15s; }
    .result:hover { border-color: rgba(128,128,128,0.55); background: rgba(128,128,128,0.04); }
    .back { font-size: 0.9rem; text-decoration: none !important; }
    .article { max-width: 46rem; margin-top: 1.2rem; }
    .article-meta { font-size: 0.85rem; opacity: 0.65; }
    .article-title { font-size: 2rem; font-weight: 700; line-height: 1.25; margin: 0.3rem 0 1rem; }
    .article-reason { font-size: 0.9rem; color: #1a7f5a; margin-bottom: 1rem; }
    .article-body { font-size: 1.02rem; line-height: 1.7; }
    .result-head { display: flex; gap: 0.6rem; align-items: baseline; }
    .result-rank { font-weight: 700; opacity: 0.6; min-width: 1.6rem; }
    .result-title { font-size: 1.08rem; font-weight: 600; }
    .result-meta, .result-body, .result-reason { display: block; }
    .result-meta { font-size: 0.8rem; opacity: 0.65; margin: 0.15rem 0 0.35rem 2.2rem; }
    .result-body { margin-left: 2.2rem; font-size: 0.93rem; }
    .result-reason { margin: 0.45rem 0 0 2.2rem; font-size: 0.88rem; color: #1a7f5a; }
    .test-badge { display: inline-block; margin: -0.6rem 0 0.6rem; padding: 0.15rem 0.6rem;
                  border-radius: 0.8rem; font-size: 0.8rem; font-weight: 600;
                  background: rgba(214,140,0,0.15); color: #a86a00; }
    .move { font-size: 0.78rem; font-weight: 700; padding: 0.05rem 0.4rem; border-radius: 0.6rem; }
    .move-up { background: rgba(26,127,90,0.15); color: #1a7f5a; }
    .move-down { background: rgba(128,128,128,0.15); color: #777; }
    .history-head { font-size: 1rem; font-weight: 600; margin-top: 0.8rem; padding-top: 1rem;
                    border-top: 1px solid rgba(128,128,128,0.25); }
    .history-summary { font-size: 0.8rem; opacity: 0.65; margin: 0.1rem 0 0.5rem; }
    .history-item { padding: 0.45rem 0; border-top: 1px solid rgba(128,128,128,0.18); }
    .history-title { font-size: 0.85rem; line-height: 1.3; display: -webkit-box;
                     -webkit-line-clamp: 2; -webkit-box-orient: vertical; overflow: hidden; }
    .history-meta { font-size: 0.72rem; opacity: 0.6; margin-top: 0.15rem; }
    .history-more { font-size: 0.75rem; opacity: 0.6; padding-top: 0.45rem;
                    border-top: 1px solid rgba(128,128,128,0.18); }
    </style>
    """,
    unsafe_allow_html=True,
)


parser = argparse.ArgumentParser()
parser.add_argument("--example", action="store_true", help="use the small fictional example data")
data_dir = DEMO_DATA_DIR if parser.parse_known_args()[0].example else PREPARED_DATA_DIR


def places(n: int) -> str:
    return "Moved 1 place" if n == 1 else f"Moved {n} places"


def category_label(category: str) -> str:
    # Same display names as the recommendation reasons use.
    return CATEGORY_NAMES.get(category, category.capitalize())


def read_time(seconds: float) -> str:
    return f"{seconds:.0f} s read" if seconds < 60 else f"{seconds / 60:.0f} min read"


def render_history(user, shown: int = 10) -> str:
    """The user's most recent reads, newest first, as a compact list."""
    rows = ['<div class="history-head">Reading history</div>']
    if not user.history:
        return rows[0] + '<div class="history-summary">No articles read yet.</div>'
    rows.append(f'<div class="history-summary">{html.escape(user.label.capitalize())}</div>')
    for event in reversed(user.history[-shown:]):
        article = app.articles[event["news_id"]]
        meta = [category_label(article.category)]
        if event.get("dwell_seconds"):
            meta.append(read_time(event["dwell_seconds"]))
        title = html.escape(article.title)
        rows.append(
            f'<div class="history-item"><div class="history-title" title="{title}">{title}</div>'
            f'<div class="history-meta">{" · ".join(meta)}</div></div>'
        )
    if len(user.history) > shown:
        rows.append(f'<div class="history-more">+ {len(user.history) - shown} earlier articles</div>')
    return "".join(rows)


@st.cache_resource(show_spinner="Loading articles and building the index…")
def load_app(path: Path) -> App:
    return build(path)


PREPARE_COMMAND = (
    "python cs410_data/prepare_pens.py --data-dir data/PENS --out-dir cs410_data/prepared "
    "--tune-from 2019-07-01 --test-from 2019-07-05"
)

if not (data_dir / "articles.jsonl").exists():
    st.title("📰 Personalized News Search")
    st.error("The PENS data is not in `cs410_data/prepared/` yet.")
    st.markdown(
        "Choose one of these, then reload this page:\n\n"
        "1. **Course staff:** download the prepared data from the Google Drive link in our "
        "project submission and unzip it into `cs410_data/`, so that the folder "
        "`cs410_data/prepared/` exists.\n"
        "2. **From the original PENS files:** put `news.tsv`, `train.tsv` and `valid.tsv` in "
        "`data/PENS/` and run the command below. It draws the same sample we used."
    )
    st.code(PREPARE_COMMAND, language="bash")
    st.markdown(
        "3. **Just look around:** restart the page with the small fictional example set: "
        "`streamlit run app.py -- --example`"
    )
    st.stop()

app = load_app(data_dir)
users = {u.user_id: u for u in app.users}

# ---- state from the URL -----------------------------------------------------
# Opening a result reloads the page, so everything needed to show the same
# results again lives in the URL: q, user, search, rec, k, compare.

DEFAULTS = {"query": "", "user": None, "search_method": "bm25", "rec_method": "profile",
            "k": 10, "compare": False}
PARAMS = {"query": "q", "user": "user", "search_method": "search", "rec_method": "rec",
          "k": "k", "compare": "compare"}


def from_url(name: str, raw: str):
    if name == "query":
        return raw
    if name == "user":
        return raw if raw in users else None
    if name == "search_method":
        return raw if raw in SEARCH_METHOD_LABELS else None
    if name == "rec_method":
        return raw if raw in REC_METHOD_LABELS else None
    if name == "k":
        return int(raw) if raw.isdigit() and 5 <= int(raw) <= 20 else None
    if name == "compare":
        return raw == "1"
    return None


for name, default in DEFAULTS.items():
    if name not in st.session_state:
        raw = st.query_params.get(PARAMS[name])
        value = from_url(name, raw) if raw is not None else None
        st.session_state[name] = default if value is None else value

opened = app.articles.get(st.query_params.get("article", ""))


def state_params(**extra: str) -> dict:
    """URL parameters for the current settings (defaults left out), plus ``extra``."""
    params = {}
    for name, default in DEFAULTS.items():
        value = st.session_state[name]
        if value != default:
            params[PARAMS[name]] = "1" if value is True else str(value)
    return {**params, **extra}


def state_url(**extra: str) -> str:
    return "?" + urlencode(state_params(**extra))


# ---- sidebar: who is searching and how --------------------------------------

with st.sidebar:
    st.header("Settings")
    user_id = st.selectbox(
        "Demo user",
        options=[None, *users],
        key="user",
        format_func=lambda uid: "None (anonymous)" if uid is None else f"{uid} · {users[uid].label}",
        help="Results are reranked by this user's reading history. "
        "Choose None for plain keyword search.",
    )
    user = users.get(user_id) if user_id else None
    with st.expander("Advanced"):
        compare = st.toggle(
            "Compare with unpersonalized results",
            key="compare",
            disabled=user is None,
            help="Show the original keyword-search order next to the personalized one.",
        )
        search_method = st.radio(
            "Search method",
            options=list(SEARCH_METHOD_LABELS),
            key="search_method",
            format_func=SEARCH_METHOD_LABELS.get,
        )
        rec_method = st.selectbox(
            "Recommendation method",
            options=list(REC_METHOD_LABELS),
            key="rec_method",
            format_func=REC_METHOD_LABELS.get,
            disabled=user is None,
        )
        k = st.slider("Number of results", min_value=5, max_value=20, key="k")

    if user is not None:
        st.markdown(render_history(user), unsafe_allow_html=True)


def render_result(result: Result, personalized: bool) -> str:
    a = result.article
    snippet = a.body if len(a.body) <= SNIPPET_CHARS else a.body[:SNIPPET_CHARS].rsplit(" ", 1)[0] + "…"
    move = ""
    if personalized and result.moved > 0:
        move = f'<span class="move move-up" title="{places(result.moved)} up after personalization">▲ {result.moved}</span>'
    elif personalized and result.moved < 0:
        move = f'<span class="move move-down" title="{places(-result.moved)} down after personalization">▼ {-result.moved}</span>'
    meta = f"{html.escape(category_label(a.category))} · {html.escape(a.topic)}"
    reason = ""
    # A reason explains why personalization kept or lifted a result; results
    # it pushed down get none.
    if personalized and result.moved >= 0 and result.reason:
        reason = f'<span class="result-reason">💡 {html.escape(result.reason)}</span>'
    link = html.escape(state_url(article=a.news_id))
    return (
        # Spans styled as blocks: Markdown splits divs nested in a link.
        f'<a class="result" href="{link}" target="_self">'
        f'<span class="result-head"><span class="result-rank">{result.rank}</span>'
        f'<span class="result-title">{html.escape(a.title)}</span>{move}</span>'
        f'<span class="result-meta">{meta}</span>'
        f'<span class="result-body">{html.escape(snippet)}</span>'
        f"{reason}</a>"
    )


def render_response(response: SearchResponse) -> None:
    if response.notice:
        st.info(response.notice)
    if not response.results:
        st.warning("No articles match this query. Try different keywords.")
        return
    st.markdown(
        "".join(render_result(r, response.personalized) for r in response.results),
        unsafe_allow_html=True,
    )


def render_article(article) -> None:
    back = "Back to results" if st.session_state.query.strip() else "Back to search"
    body = re.sub(r"\s{2,}", " ", article.body).strip() or "This article has no text."
    st.markdown(
        f'<a class="back" href="{html.escape(state_url())}" target="_self">← {back}</a>'
        '<div class="article">'
        f'<div class="article-meta">{html.escape(category_label(article.category))} · '
        f"{html.escape(article.topic)}</div>"
        f'<div class="article-title">{html.escape(article.title)}</div>'
        f'<div class="article-body">{html.escape(body)}</div></div>',
        unsafe_allow_html=True,
    )


def use_example() -> None:
    st.session_state.query = st.session_state.example
    st.session_state.example = None


# ---- main: one article, or the query and its results ---------------------------

if opened is not None:
    st.query_params.from_dict(state_params(article=opened.news_id))
    render_article(opened)
    st.stop()

st.title("📰 Personalized News Search")
if app.example_data:
    st.markdown('<span class="test-badge">🧪 Test mode · example data</span>', unsafe_allow_html=True)
st.caption(
    "Search news by keyword. Pick a demo user to rerank the same results by that "
    "user's interests, with a short reason for the suggestions."
)

query = st.text_input("Search", key="query", placeholder="e.g. basketball game", label_visibility="collapsed")
st.pills("Try", EXAMPLE_QUERIES, key="example", on_change=use_example, label_visibility="collapsed")

# Keep the URL in step with the settings, so a reload or "back" shows the same page.
st.query_params.from_dict(state_params())

if query.strip():
    history = list(user.history) if user else []
    response = search(
        query,
        retrieve=app.retrieve,
        rank=app.rank,
        articles=app.articles,
        k=k,
        search_method=search_method,
        history=history,
        personalize=user is not None,
        rec_method=rec_method,
    )
    if compare and response.personalized:
        baseline = search(
            query, retrieve=app.retrieve, rank=app.rank, articles=app.articles,
            k=k, search_method=search_method,
        )
        left, right = st.columns(2)
        with left:
            st.subheader("Unpersonalized")
            render_response(baseline)
        with right:
            st.subheader(f"Personalized for {user.user_id}")
            render_response(response)
    else:
        render_response(response)
else:
    st.caption("Enter a keyword or click an example above to start.")
