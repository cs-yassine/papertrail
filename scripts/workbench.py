"""Local review workbench (`make workbench`): blind stance labelling and a read-only paper browser.

A tool for the owner, not the product UI. It never calls an LLM, never writes to Neo4j (READ
sessions only), writes only docs/reviews/*.csv, and never reads Claude Code's suggested
stances: the owner labels blind (ADR-0017); the suggestions are revealed only afterwards.
"""

from __future__ import annotations

from collections import Counter

import streamlit as st
from neo4j import GraphDatabase

from papertrail import catalog
from papertrail.config import get_settings
from papertrail.domain.topics import NEUTRAL
from papertrail.review.labels import REVIEWS_DIR, LabelStore
from papertrail.review.queries import paper_claims, paper_overview
from papertrail.review.sources import read_abstract

UNSURE = "unsure"  # labelling-only value; must be resolved before stances are written
STANCES = LabelStore(REVIEWS_DIR / "stances.csv", key="arxiv_id", value="stance")


def stance_view() -> None:
    s = get_settings()
    topics = catalog.load_topics(s.topics_path)
    entries = catalog.load_manifest(s.ingest_manifest_path, topics)
    ids = [e.arxiv_id for e in entries]
    labels = STANCES.latest()
    done = sum(1 for k in ids if k in labels and labels[k]["stance"] != UNSURE)
    unsure = sum(1 for k in ids if k in labels and labels[k]["stance"] == UNSURE)
    st.progress(done / len(ids), text=f"{done} / {len(ids)} labelled · {unsure} unsure")

    if "i" not in st.session_state:
        st.session_state.i = STANCES.next_unlabelled(ids, skip=frozenset({UNSURE}))
    cols = st.columns(3)
    if cols[0].button("◀ Previous"):
        st.session_state.i = max(0, st.session_state.i - 1)
    if cols[1].button("Next unlabelled"):
        st.session_state.i = STANCES.next_unlabelled(ids, skip=frozenset({UNSURE}))
    if cols[2].button("Next ▶"):
        st.session_state.i = min(len(ids) - 1, st.session_state.i + 1)
    if st.session_state.i >= len(ids):
        st.success("Every paper has a stance other than unsure.")
        st.session_state.i = len(ids) - 1

    entry = entries[st.session_state.i]
    topic = topics[entry.topic]
    meta = read_abstract(s.ingest_raw_dir, entry.arxiv_id)
    st.caption(f"Paper {st.session_state.i + 1} of {len(ids)} · {entry.arxiv_id}")
    st.subheader(meta.title if meta else entry.title)
    st.markdown(
        f"{meta.year if meta else ''} · [arXiv abstract](https://arxiv.org/abs/{entry.arxiv_id})"
    )
    if meta:
        st.write(meta.abstract)
    else:
        st.warning("Abstract not fetched yet: open the arXiv link.")
    st.markdown(f"**Topic:** `{entry.topic}` — {topic.question}")
    st.info(topic.rules)

    options = [*topic.positions, NEUTRAL, UNSURE]
    current = labels.get(entry.arxiv_id, {})
    with st.form(f"stance-{entry.arxiv_id}"):
        choice = st.radio(
            "Stance",
            options,
            index=options.index(current["stance"]) if current.get("stance") in options else None,
        )
        note = st.text_input("Note (optional, one line)", value=current.get("note", ""))
        if st.form_submit_button("Save and go to next unlabelled"):
            if choice is None:
                st.error("Pick a stance first.")
            else:
                STANCES.save(entry.arxiv_id, choice, note)
                st.session_state.i = STANCES.next_unlabelled(ids, skip=frozenset({UNSURE}))
                st.rerun()


def browser_view() -> None:
    s = get_settings()
    driver = GraphDatabase.driver(s.neo4j_uri, auth=(s.neo4j_user, s.neo4j_password))
    try:
        rows = paper_overview(driver, s.neo4j_database)
        st.subheader("Corpus overview (graph)")
        by = Counter((r["topic"], r["stance"] or "(no stance yet)") for r in rows)
        st.dataframe(
            [{"topic": t, "stance": s_, "papers": n} for (t, s_), n in sorted(by.items())],
            use_container_width=True,
        )
        claims = [r["active_claims"] for r in rows if r["active_claims"]]
        if claims:
            st.caption(
                f"{len(rows)} papers in the graph · active claims per paper with claims: "
                f"mean {sum(claims) / len(claims):.1f}, min {min(claims)}, max {max(claims)}"
            )
        st.dataframe(rows, use_container_width=True)
        pick = st.selectbox("Paper", [r["arxiv_id"] for r in rows])
        if pick:
            claims = paper_claims(driver, s.neo4j_database, pick)
            for section in sorted({c["section"] for c in claims}):
                st.markdown(f"**{section}**")
                st.dataframe(
                    [c for c in claims if c["section"] == section], use_container_width=True
                )
    finally:
        driver.close()


st.set_page_config(page_title="PaperTrail review workbench", layout="wide")
view = st.sidebar.radio("View", ["Stance labelling", "Paper browser"])
if view == "Stance labelling":
    stance_view()
else:
    browser_view()
