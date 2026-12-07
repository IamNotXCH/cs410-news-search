"""Web page: keyword news search with optional personalized reranking.

Run with ``streamlit run app.py``. To use a local PENS run instead of the
bundled demo data: ``streamlit run app.py -- --data-dir cs410_data/prepared``.
"""

from __future__ import annotations

import argparse
import html
from pathlib import Path

import streamlit as st

from cs410_app.data import DEMO_DATA_DIR
from cs410_app.search import Result, SearchResponse, search
from cs410_app.wiring import App, build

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
    .result { padding: 0.9rem 1rem; margin-bottom: 0.7rem; border-radius: 0.5rem;
              border: 1px solid rgba(128,128,128,0.25); }
    .result-head { display: flex; gap: 0.6rem; align-items: baseline; }
    .result-rank { font-weight: 700; opacity: 0.6; min-width: 1.6rem; }
    .result-title { font-size: 1.08rem; font-weight: 600; }
    .result-meta { font-size: 0.8rem; opacity: 0.65; margin: 0.15rem 0 0.35rem 2.2rem; }
    .result-body { margin-left: 2.2rem; font-size: 0.93rem; }
    .result-reason { margin: 0.45rem 0 0 2.2rem; font-size: 0.88rem; color: #1a7f5a; }
    .test-badge { display: inline-block; margin: -0.6rem 0 0.6rem; padding: 0.15rem 0.6rem;
                  border-radius: 0.8rem; font-size: 0.8rem; font-weight: 600;
                  background: rgba(214,140,0,0.15); color: #a86a00; }
    .placeholder-note { margin: 0 0 0.7rem; padding: 0.45rem 0.8rem; border-radius: 0.5rem;
                        font-size: 0.88rem; background: rgba(214,140,0,0.1); color: #a86a00; }
    .move { font-size: 0.78rem; font-weight: 700; padding: 0.05rem 0.4rem; border-radius: 0.6rem; }
    .move-up { background: rgba(26,127,90,0.15); color: #1a7f5a; }
    .move-down { background: rgba(128,128,128,0.15); color: #777; }
    </style>
    """,
    unsafe_allow_html=True,
)


parser = argparse.ArgumentParser()
parser.add_argument("--data-dir", type=Path, default=DEMO_DATA_DIR)
data_dir = parser.parse_known_args()[0].data_dir.resolve()


def method_label(labels: dict, method: str) -> str:
    return labels[method] if app.connected(method) else f"{labels[method]} · not connected"


def warn_if_unconnected(method: str) -> None:
    if not app.connected(method):
        st.caption("⚠️ Not connected yet; results are placeholders.")


def places(n: int) -> str:
    return "Moved 1 place" if n == 1 else f"Moved {n} places"


def read_time(seconds: float) -> str:
    return f"{seconds:.0f} s read" if seconds < 60 else f"{seconds / 60:.0f} min read"


@st.cache_resource(show_spinner="Loading articles and building the index…")
def load_app(path: Path) -> App:
    return build(path)


app = load_app(data_dir)
users = {u.user_id: u for u in app.users}

# ---- sidebar: who is searching and how --------------------------------------

with st.sidebar:
    st.header("Settings")
    user_id = st.selectbox(
        "Demo user",
        options=[None, *users],
        format_func=lambda uid: "None (anonymous)" if uid is None else f"{uid} · {users[uid].label}",
    )
    user = users.get(user_id) if user_id else None
    personalize = st.toggle(
        "Personalize results",
        value=False,
        disabled=user is None,
        help="Rerank the search results by the selected user's reading history.",
    )
    with st.expander("Advanced"):
        compare = st.toggle(
            "Compare with unpersonalized results",
            value=False,
            disabled=not personalize,
            help="Show the original keyword-search order next to the personalized one.",
        )
        search_method = st.radio(
            "Search method",
            options=list(SEARCH_METHOD_LABELS),
            format_func=lambda m: method_label(SEARCH_METHOD_LABELS, m),
        )
        warn_if_unconnected(search_method)
        rec_method = st.selectbox(
            "Recommendation method",
            options=list(REC_METHOD_LABELS),
            format_func=lambda m: method_label(REC_METHOD_LABELS, m),
            disabled=not personalize,
        )
        if personalize:
            warn_if_unconnected(rec_method)
        k = st.slider("Number of results", min_value=5, max_value=20, value=10)

    if user is not None:
        st.divider()
        st.subheader("Reading history")
        if not user.history:
            st.caption("No articles read yet.")
        for event in reversed(user.history[-10:]):
            title = app.articles[event["news_id"]].title
            seconds = event.get("dwell_seconds")
            st.caption(f"• {title} · {read_time(seconds)}" if seconds else f"• {title}")
        if len(user.history) > 10:
            st.caption(f"…and {len(user.history) - 10} earlier articles")

# ---- main: query and results -------------------------------------------------

st.title("📰 Personalized News Search")
if app.sample_data:
    st.markdown('<span class="test-badge">🧪 Test mode · sample data</span>', unsafe_allow_html=True)
st.caption(
    "Search news by keyword. Pick a demo user and turn on personalization to rerank "
    "the same results by that user's interests, with a reason for each move."
)

if "query" not in st.session_state:
    st.session_state.query = ""

query = st.text_input("Search", key="query", placeholder="e.g. basketball game", label_visibility="collapsed")


def use_example() -> None:
    st.session_state.query = st.session_state.example
    st.session_state.example = None


st.pills("Try", EXAMPLE_QUERIES, key="example", on_change=use_example, label_visibility="collapsed")


def render_result(result: Result, personalized: bool) -> str:
    a = result.article
    snippet = a.body if len(a.body) <= SNIPPET_CHARS else a.body[:SNIPPET_CHARS].rsplit(" ", 1)[0] + "…"
    move = ""
    if personalized and result.moved > 0:
        move = f'<span class="move move-up" title="{places(result.moved)} up after personalization">▲ {result.moved}</span>'
    elif personalized and result.moved < 0:
        move = f'<span class="move move-down" title="{places(-result.moved)} down after personalization">▼ {-result.moved}</span>'
    meta = f"{html.escape(a.category.capitalize())} · {html.escape(a.topic)}"
    reason = ""
    # A reason explains why personalization kept or lifted a result; results
    # it pushed down get none.
    if personalized and result.moved >= 0 and result.reason:
        reason = f'<div class="result-reason">💡 {html.escape(result.reason)}</div>'
    return (
        '<div class="result">'
        f'<div class="result-head"><span class="result-rank">{result.rank}</span>'
        f'<span class="result-title">{html.escape(a.title)}</span>{move}</div>'
        f'<div class="result-meta">{meta}</div>'
        f'<div class="result-body">{html.escape(snippet)}</div>'
        f"{reason}</div>"
    )


def placeholder_note(response: SearchResponse) -> str | None:
    parts = []
    if not app.connected(search_method):
        parts.append(f"{SEARCH_METHOD_LABELS[search_method]} search")
    if response.personalized and not app.connected(rec_method):
        parts.append(f"{REC_METHOD_LABELS[rec_method]} ranking")
    if not parts:
        return None
    verb = "is" if len(parts) == 1 else "are"
    return f"🧪 Placeholder results: {' and '.join(parts)} {verb} not connected yet."


def render_response(response: SearchResponse) -> None:
    note = placeholder_note(response)
    if note and response.results:
        st.markdown(f'<div class="placeholder-note">{html.escape(note)}</div>', unsafe_allow_html=True)
    if response.notice:
        st.info(response.notice)
    if not response.results:
        st.warning("No articles match this query. Try different keywords.")
        return
    st.markdown(
        "".join(render_result(r, response.personalized) for r in response.results),
        unsafe_allow_html=True,
    )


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
        personalize=personalize,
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
