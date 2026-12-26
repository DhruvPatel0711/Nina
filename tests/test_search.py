import pytest

from engine.core.contracts import DataClass
from engine.core.models import ModelError
from engine.core.store import VISIBLE, Store
from engine.rag.search import Plan, fuse, search
from fakes import add, make_service

PAPER = "# Birds\nThe heron eats fish at dawn.\n# Rocks\nGranite holds quartz and feldspar."


@pytest.fixture
def nina(tmp_path):
    s = make_service(tmp_path)
    yield s
    s.close()


def run(nina, query, user="ana", **plan):
    return search(nina.store, nina.models, query, user, DataClass.PRIVATE, Plan(**plan))


def test_word_search_ranks_the_rare_word_first_and_reads_no_syntax(nina):
    add(nina, PAPER)
    model = nina.models.embed_model
    assert nina.store.matching('What "holds" AND quartz* NEAR(x) - ?', model, "ana", 5)[0].chunk.text.startswith("Rocks")
    assert nina.store.matching("eating herons", model, "ana", 5)[0].chunk.text.startswith("Birds")
    assert nina.store.matching("?!", model, "ana", 5) == []


def test_word_search_shows_nothing_of_other_users(nina):
    for n in range(20):
        add(nina, f"The heron eats fish, note {n}.", user="ben")
    add(nina, "A long text about granite in which one heron is named only in passing.", user="ana")
    assert len(nina.store.matching("heron eats fish", nina.models.embed_model, "ana", 5)) == 1
    assert nina.store.matching("heron", nina.models.embed_model, "eve", 5) == []


def test_word_index_follows_the_chunks(nina, tmp_path):
    add(nina, PAPER)
    newer = make_service(tmp_path, parser_version="2")
    add(newer, PAPER)
    assert newer.store.db.execute("SELECT count(*) FROM words").fetchone()[0] == 2
    newer.store.db.execute("DROP TABLE words")  # A library from before word search existed.
    newer.close()
    again = Store(tmp_path)
    assert again.matching("quartz", nina.models.embed_model, "ana", 5)
    again.close()


def test_fusion_prefers_what_both_lists_found(nina):
    add(nina, PAPER)
    birds, rocks = sorted(run(nina, "heron")[-1].hits, key=lambda e: e.chunk.text)
    assert [e.chunk.text[:5] for e in fuse([[birds], [rocks, birds]])] == ["Birds", "Rocks"]


def test_steps_are_recorded_in_order_and_the_reranker_has_the_last_word(nina, monkeypatch):
    add(nina, PAPER)
    monkeypatch.setattr(nina.models, "rerank", lambda q, texts, dc: [float("Rocks" in t) for t in texts], raising=False)
    monkeypatch.setattr(nina.models, "match", lambda q, texts, dc: [float("Birds" in t) for t in texts])
    nina.models.reply = {"queries": ["heron diet", " ", "bird food", "one too many"]}
    steps = run(nina, "What does the heron eat?", words=True, rewrite=True, match=True, rerank=True)
    assert [s.name for s in steps] == ["rewrite", "vector", "words", "vector", "words", "vector", "words", "fused", "matched", "reranked"]
    assert steps[0].queries == ["What does the heron eat?", "heron diet", "bird food"]
    assert steps[-1].hits[0].chunk.text.startswith("Rocks") and steps[-2].hits[0].chunk.text.startswith("Birds")


def test_word_search_runs_the_match_once_not_once_for_each_chunk(nina):
    """The first version took over a minute on 9,636 chunks. In SQLite's plan, "=" is one lookup for each allowed chunk."""
    sent = []
    nina.store.db.set_trace_callback(sent.append)
    nina.store.matching("heron", nina.models.embed_model, "ana", 5)
    nina.store.db.set_trace_callback(None)
    query = next(q for q in sent if "words MATCH" in q)

    def full_text_step(sql):
        return next(r["detail"] for r in nina.store.db.execute(f"EXPLAIN QUERY PLAN {sql}") if "words VIRTUAL TABLE" in r["detail"])
    assert "=" not in full_text_step(query)
    assert "=" in full_text_step(query.replace("+rowid", "rowid"))  # Control: the slow version is recognised.


def test_what_a_user_may_see_is_read_from_an_index_not_from_every_passage(nina):
    def step(sql):
        plan = nina.store.db.execute(f"EXPLAIN QUERY PLAN {sql}", ("m", "ana", "ana"))
        return next(r["detail"] for r in plan if r["detail"].split()[1] == "c")
    assert "COVERING INDEX chunks_visible" in step(VISIBLE)
    assert "COVERING" not in step(VISIBLE.replace("chunks c", "chunks c NOT INDEXED"))  # Control: the slow version is recognised.


def test_a_failed_rewording_searches_with_the_users_own_words(nina, monkeypatch):
    add(nina, PAPER)

    def ramble(*args, **kwargs):
        raise ModelError("the model's reply was not valid JSON (stopped by: length)")
    monkeypatch.setattr(nina.models, "chat", ramble)
    steps = run(nina, "What does the heron eat?", words=True, rewrite=True)
    assert steps[0].queries == ["What does the heron eat?"]
    assert steps[-1].hits[0].chunk.text.startswith("Birds")
