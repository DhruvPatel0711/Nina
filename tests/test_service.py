import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest

from engine.core.contracts import DataClass
from engine.core.store import Store
from engine.jobs.queue import only_worker
from engine.rag.search import Plan
from engine.service import BadFile
from fakes import PDF, add, make_service, office

PAPER = "# Birds\nThe heron eats fish at dawn.\n# Rocks\nGranite holds quartz and feldspar."


@pytest.fixture
def nina(tmp_path):
    s = make_service(tmp_path)
    yield s
    s.close()


def count(service, table):
    return service.store.db.execute(f"SELECT count(*) FROM {table}").fetchone()[0]


def test_answer_cites_the_passage_the_model_picked(nina):
    assert add(nina, PAPER)["state"] == "done"
    nina.models.reply = {"supported": True, "answer": "Fish.", "passages": [1, 1, 99]}
    got = nina.ask("What does the heron eat?", "ana")
    assert not got.answer.abstained
    assert [(c.snippet, c.locator.page) for c in got.answer.citations] == [("Birds", 1), ("The heron eats fish at dawn.", 2)]


def test_cited_names_the_passages_used_even_when_they_share_a_heading(nina):
    add(nina, f"# Birds\nThe heron eats fish. {'a' * 1400}\nThe owl eats mice. {'b' * 1400}")
    nina.models.reply = {"supported": True, "answer": "Fish and mice.", "passages": [2, 0, 1, 2, -1, 3]}
    got = nina.ask("What do the heron and the owl eat?", "ana")
    first, second = (e.chunk.sources for e in got.evidence)
    assert first[0] == second[0] and first[0].snippet == "Birds"
    assert got.cited == [2, 1] and got.answer.citations == [*second, first[1]]


@pytest.mark.parametrize("reply", [{"supported": False, "answer": "", "passages": []}, {"supported": True, "answer": "Fish.", "passages": [9]},
                                   {"supported": True, "answer": "Fish.", "passages": []}, {"supported": True, "answer": " ", "passages": [1]},
                                   {"supported": False, "answer": "Fish.", "passages": [1]}])
def test_abstains_without_usable_support_but_shows_what_it_found(nina, reply):
    add(nina, PAPER)
    nina.models.reply = reply
    got = nina.ask("What does the heron eat?", "ana")
    assert got.answer.abstained and got.evidence and got.cited == []


def test_empty_library_abstains_without_calling_the_model(nina):
    got = nina.ask("Anything?", "ana")
    assert got.answer.abstained and got.cited == [] and not nina.models.prompts


def test_same_file_twice_makes_no_duplicates_and_no_new_work(nina):
    first = add(nina, PAPER)
    before, embedded = [count(nina, t) for t in ("documents", "jobs", "chunks", "vectors")], nina.models.embedded
    assert add(nina, PAPER, name="renamed.pdf")["job_id"] == first["job_id"]
    assert [count(nina, t) for t in ("documents", "jobs", "chunks", "vectors")] == before == [1, 1, 2, 2]
    assert nina.models.embedded == embedded


def test_new_parser_version_rebuilds_the_index_without_leftovers(nina, tmp_path):
    add(nina, PAPER)
    newer = make_service(tmp_path, parser_version="2")
    embedded = newer.models.embedded
    add(newer, PAPER)
    assert newer.models.embedded > embedded and count(newer, "chunks") == count(newer, "vectors") == 2
    newer.close()


def test_other_users_see_nothing_even_when_theirs_is_the_worst_match(nina):
    for n in range(20):
        add(nina, f"The heron eats fish, note {n}.", user="ben")
    add(nina, "Granite holds quartz.", user="ana")
    assert [e.chunk.text for e in nina.search("heron eats fish", "ana")] == ["Granite holds quartz."]
    assert nina.search("heron eats fish", "eve") == []
    job = add(nina, "The heron eats fish, note 0.", user="ben")
    assert nina.job(job["job_id"], "ana") is None


def test_shared_documents_are_found(nina):
    job = add(nina, PAPER, user="ben")
    doc = nina.store.document(job["doc_id"])
    nina.store.add_document(doc.model_copy(update={"access": doc.access.model_copy(update={"shared_with": frozenset({"ana"})})}))
    assert nina.search("heron", "ana") and not nina.search("heron", "eve")


def test_library_lists_only_what_the_user_may_see_newest_first(nina):
    add(nina, "Granite.", name="old.pdf", data_class=DataClass.PUBLIC)
    shared = nina.store.document(add(nina, "Quartz.", user="ben", name="shared.pdf")["doc_id"])
    add(nina, "Feldspar.", user="ben", name="secret.pdf")
    access = shared.access.model_copy(update={"shared_with": frozenset({"ana"})})
    nina.store.add_document(shared.model_copy(update={"access": access}))
    failed = nina.ingest(PDF, "bad.pdf", "ana")
    nina.work()
    add(nina, "Granite.", data_class=DataClass.PRIVATE)  # The same file again: only its access changes.
    bad, theirs, old = nina.documents("ana")
    assert [bad["filename"], theirs["filename"], old["filename"]] == ["bad.pdf", "shared.pdf", "old.pdf"]
    assert (bad["job_id"], bad["state"], bad["stage"]) == (failed, "failed", "parse") and "no text found" in bad["error"]
    assert (old["state"], old["stage"], old["error"], old["data_class"]) == ("done", None, None, "private")
    assert nina.file(theirs["doc_id"], "ana") and nina.documents("eve") == []


def test_changed_data_class_reaches_chunks_already_indexed(nina):
    add(nina, PAPER, data_class=DataClass.PUBLIC)
    add(nina, PAPER, data_class=DataClass.PRIVATE)
    assert {e.chunk.access.data_class for e in nina.search("heron", "ana")} == {DataClass.PRIVATE}


@pytest.mark.parametrize("body, why", [(b"", "not a PDF"), (b"hello", "not a PDF"), (b"x" * 2000 + b"%PDF-", "not a PDF"), (office("evil.exe"), "not a PDF"),
                                       (b"PK damaged", "damaged"), (b"\xd0\xcf\x11\xe0 old", "password")])
def test_other_files_are_refused_with_the_reason(nina, body, why):
    with pytest.raises(BadFile, match=why):
        nina.ingest(body, "a.pdf", "ana")
    assert count(nina, "documents") == 0


def test_failed_file_reports_why_does_not_block_others_and_can_be_retried(nina):
    bad, good = nina.ingest(PDF, "bad.pdf", "ana"), nina.ingest(PDF + b"\nThe heron eats fish.", "ok.pdf", "ana")
    nina.work()
    assert nina.job(bad, "ana")["state"] == "failed" and "no text found" in nina.job(bad, "ana")["error"]
    assert nina.job(good, "ana")["state"] == "done"
    nina.ingest(PDF, "bad.pdf", "ana")
    assert nina.job(bad, "ana")["state"] == "queued"


def test_only_one_worker_at_a_time(nina):
    with only_worker(nina.store) as first, only_worker(nina.store) as second:
        assert first and not second
        assert nina.work() is False


def test_a_new_database_can_be_opened_by_several_at_once(tmp_path):
    with ThreadPoolExecutor(4) as pool:
        for n in range(20):
            for opened in [pool.submit(Store, tmp_path / str(n)) for _ in range(4)]:
                opened.result().close()


KILLED = """
import sys, time
sys.path[:0] = [{root!r}, {tests!r}]
from fakes import add, make_service
s = make_service({storage!r})
def hang(*a):
    print("embedding", flush=True)
    time.sleep(60)
s.models.embed = hang
add(s, {paper!r})
"""


def test_killed_import_resumes_after_the_last_finished_stage(tmp_path):
    root = Path(__file__).parents[1]
    code = KILLED.format(root=str(root), tests=str(root / "tests"), storage=str(tmp_path), paper=PAPER)
    p = subprocess.Popen([sys.executable, "-c", code], stdout=subprocess.PIPE, text=True)
    assert p.stdout.readline().strip() == "embedding"
    p.kill()
    p.wait()

    def must_not_run(*_):
        raise AssertionError("parsed again")
    s = make_service(tmp_path, parse=must_not_run)
    job_id, state = s.store.db.execute("SELECT job_id, state FROM jobs").fetchone()
    assert state == "running"
    for _ in range(50):  # Windows may free the dead process's lock a moment later.
        if s.work():
            break
        time.sleep(0.1)
    assert s.job(job_id, "ana")["state"] == "done" and count(s, "vectors") == 2
    s.close()


def test_passage_numbers_stay_out_of_the_answer_text(nina):
    add(nina, PAPER)
    nina.models.reply = {"supported": True, "answer": "Fish [1]. Share in [0, 1], see ref [12] and x[1].", "passages": [1]}
    assert nina.ask("What does the heron eat?", "ana").answer.text == "Fish. Share in [0, 1], see ref [12] and x[1]."


def test_trace_shows_the_place_of_each_passage_in_each_step(nina, monkeypatch):
    add(nina, f"{PAPER}\n# Fish\nThe heron eats fish, says the heron.")
    monkeypatch.setattr("engine.service.PLAN", Plan(words=True, rerank=True, rerank_pool=2))
    monkeypatch.setattr(nina.models, "rerank", lambda q, texts, dc: list(range(len(texts))))  # Turns the first two round.
    nina.models.reply = {"supported": True, "answer": "Fish.", "passages": [1]}
    got = nina.ask("What does the heron eat?", "ana")
    assert [s.name for s in got.trace.steps] == ["vector", "words", "fused", "reranked"]
    assert [p.places[2:] for p in got.trace.passages] == [[2, 1], [1, 2], [3, None]]
    assert [p.chunk_id for p in got.trace.passages[:2]] == [e.chunk.chunk_id for e in got.evidence]
    assert got.trace.passages[0].place in ("p. 2", "p. 6") and got.trace.passages[2].places[1] is None  # "Rocks" shares no word.


def test_a_new_embedding_model_reindexes_old_papers_without_parsing_again(tmp_path):
    old = make_service(tmp_path)
    old.models.embed_model = "nomic-embed-text"
    add(old, PAPER)
    old.close()

    def no_parse(*_):
        raise AssertionError("parsed again")
    new = make_service(tmp_path, parse=no_parse)
    assert new.search("heron", "ana") == []
    new.refresh()
    new.work()
    assert new.search("heron", "ana")
    new.refresh()
    assert new.documents("ana")[0]["state"] == "done"  # Nothing left to do, so nothing is queued.
    new.close()
