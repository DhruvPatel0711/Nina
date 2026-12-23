import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest

from engine.core.contracts import DataClass
from engine.core.store import Store
from engine.jobs.queue import only_worker
from engine.service import BadFile
from fakes import PDF, add, make_service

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


@pytest.mark.parametrize("reply", [{"supported": False, "answer": "", "passages": []}, {"supported": True, "answer": "Fish.", "passages": [9]},
                                   {"supported": True, "answer": "Fish.", "passages": []}, {"supported": True, "answer": " ", "passages": [1]},
                                   {"supported": False, "answer": "Fish.", "passages": [1]}])
def test_abstains_without_usable_support_but_shows_what_it_found(nina, reply):
    add(nina, PAPER)
    nina.models.reply = reply
    got = nina.ask("What does the heron eat?", "ana")
    assert got.answer.abstained and got.evidence


def test_empty_library_abstains_without_calling_the_model(nina):
    assert nina.ask("Anything?", "ana").answer.abstained and not nina.models.prompts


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


def test_changed_data_class_reaches_chunks_already_indexed(nina):
    add(nina, PAPER, data_class=DataClass.PUBLIC)
    add(nina, PAPER, data_class=DataClass.PRIVATE)
    assert {e.chunk.access.data_class for e in nina.search("heron", "ana")} == {DataClass.PRIVATE}


@pytest.mark.parametrize("body", [b"", b"hello", b"x" * 2000 + b"%PDF-"])
def test_only_pdfs_are_accepted(nina, body):
    with pytest.raises(BadFile):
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
