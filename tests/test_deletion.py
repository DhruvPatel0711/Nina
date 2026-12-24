"""Deleting a paper or a note must leave none of its content in any of Nina's files. The proof looks for the content itself."""
import sqlite3
import threading

import pytest

from engine.core.store import BadBackup, Store
from engine.service import BadFile, Service
from fakes import PDF, add, make_service

SECRET = "The quokkas of Zanthor prefer marzipan."
NEEDLES = [SECRET.encode(), b"Zanthor", b"zanthor", b"anthor"]  # The word index stores stems, and may cut off a shared start.


def traces(root) -> list[str]:
    """Every file under the storage folder that still holds a needle, in its raw bytes."""
    return sorted(p.name for p in root.rglob("*") if p.is_file() and any(n in p.read_bytes() for n in NEEDLES))


def fill(nina):
    for n in range(30):  # Enough other text that the word index has parts to merge.
        add(nina, f"Filler paper {n} about herons and rivers.", name=f"{n}.pdf")


def paper(nina, name="secret.pdf"):
    return next(d["doc_id"] for d in nina.documents("ana") if d["filename"] == name)


def test_a_deleted_paper_leaves_no_trace_and_the_receipt_counts_it(tmp_path):
    nina = make_service(tmp_path)
    fill(nina)
    add(nina, SECRET, name="secret.pdf")
    before = {t: nina.store.db.execute(f"SELECT count(*) FROM {t}").fetchone()[0] for t in ("vectors", "words", "chunks", "stages", "jobs", "documents")}
    assert len(traces(tmp_path)) >= 2  # The control: the same look finds it in the PDF and in the database.
    got = nina.delete(paper(nina), "ana")
    assert got.removed == {"vectors": 1, "words": 1, "chunks": 1, "stages": 4, "jobs": 1, "documents": 1} and got.files == 1 and got.erased
    assert traces(tmp_path) == []
    assert {t: nina.store.db.execute(f"SELECT count(*) FROM {t}").fetchone()[0] for t in before} == {t: n - got.removed[t] for t, n in before.items()}
    assert not any("Zanthor" in e.chunk.text for e in nina.search("quokkas Zanthor marzipan", "ana"))
    nina.close()


def test_rows_deleted_without_tidying_are_still_in_the_file(tmp_path):
    """The control for the test above: SQLite alone does not erase."""
    nina = make_service(tmp_path)
    fill(nina)
    add(nina, SECRET, name="secret.pdf")
    nina.store.delete_document(paper(nina), "ana")
    assert "nina.db" in " ".join(traces(tmp_path))
    nina.close()
    again = make_service(tmp_path)  # A crash before the clean-up: the next start still knows that there is something to do.
    assert again.tidy() and traces(tmp_path) == []
    again.close()


def test_a_forgotten_note_and_the_text_it_had_before_leave_no_trace(tmp_path):
    nina = make_service(tmp_path)
    note = nina.remember(SECRET, "ana")
    nina.remember("They also like tea.", "ana", "update", note.memory_id)
    got = nina.forget(note.memory_id, "ana")
    assert got.removed == {"memory_vectors": 1, "memory_words": 1, "memories": 1} and got.files == 0 and got.erased
    assert traces(tmp_path) == []
    nina.close()


def test_only_the_owner_deletes_and_a_shared_file_stays(tmp_path):
    nina = make_service(tmp_path)
    add(nina, SECRET, name="secret.pdf")
    add(nina, SECRET, user="ben", name="secret.pdf")
    assert nina.delete(paper(nina), "ben") is None and nina.delete("doc_none", "ana") is None
    assert nina.delete(paper(nina), "ana").files == 0
    assert nina.file(nina.documents("ben")[0]["doc_id"], "ben")[0].exists() and nina.search("quokkas", "ben")
    assert nina.delete(nina.documents("ben")[0]["doc_id"], "ben").files == 1 and traces(tmp_path) == []
    nina.close()


def test_a_reader_in_the_way_is_reported_and_the_clean_up_is_done_later(tmp_path):
    nina = make_service(tmp_path)
    add(nina, SECRET, name="secret.pdf")
    nina.store.db.execute("PRAGMA busy_timeout = 100")
    other = sqlite3.connect(tmp_path / "nina.db", isolation_level=None)
    other.execute("BEGIN")
    other.execute("SELECT count(*) FROM documents").fetchone()
    assert not nina.delete(paper(nina), "ana").erased
    assert not nina.tidy()
    other.close()
    assert nina.tidy() and traces(tmp_path) == []
    nina.close()


def test_a_paper_deleted_during_its_import_does_not_come_back(tmp_path):
    started, go_on = threading.Event(), threading.Event()

    def slow(document, path):
        from fakes import fake_parse
        got = fake_parse(document, path)
        started.set()
        go_on.wait(10)
        return got

    nina, other = make_service(tmp_path, parse=slow), make_service(tmp_path)
    job = nina.ingest(PDF + b"\n" + SECRET.encode(), "secret.pdf", "ana")
    worker = threading.Thread(target=nina.work)
    worker.start()
    assert started.wait(10)
    assert other.delete(paper(other), "ana").erased
    go_on.set()
    worker.join()
    assert other.job(job, "ana") is None and other.documents("ana") == [] and traces(tmp_path) == []
    with pytest.raises(BadFile):
        other.finish(job, "ana")
    nina.close(), other.close()


def test_an_old_value_is_not_used_once_its_replacement_is_forgotten(tmp_path):
    nina = make_service(tmp_path, {"supported": False, "answer": "", "passages": []})
    first = nina.remember("I live in Port Ellery.", "ana")
    second = nina.remember("I moved to Dunmarrow.", "ana", "supersede", first.memory_id)
    third = nina.remember("I moved to Selby.", "ana", "supersede", second.memory_id)
    assert len(nina.ask("Where did I live?", "ana").memories) == 3  # While the present value is known, the past can be asked for.
    nina.forget(third.memory_id, "ana")
    assert nina.ask("Where do I live?", "ana").memories == [] and len(nina.memories("ana")) == 2
    nina.close()


def test_a_restored_backup_finds_the_same_and_holds_nothing_deleted(tmp_path):
    nina = make_service(tmp_path / "a")
    fill(nina)
    add(nina, SECRET, name="secret.pdf")
    nina.remember("I like tea.", "ana")
    nina.delete(paper(nina), "ana")
    nina.backup(tmp_path / "b")
    assert traces(tmp_path / "b") == []
    Service.restore(tmp_path / "b", tmp_path / "c")
    back = make_service(tmp_path / "c")
    assert back.search("herons rivers 7", "ana", 20) == nina.search("herons rivers 7", "ana", 20)
    assert back.memories("ana") == nina.memories("ana") and all(back.file(d["doc_id"], "ana")[0].exists() for d in back.documents("ana"))
    nina.close(), back.close()


def test_a_backup_never_overwrites_and_a_damaged_one_restores_nothing(tmp_path):
    nina = make_service(tmp_path / "a")
    add(nina, SECRET)
    with pytest.raises(BadBackup, match="outside"):
        nina.backup(tmp_path / "a" / "files" / "b")
    nina.backup(tmp_path / "b")
    with pytest.raises(BadBackup, match="not empty"):
        nina.backup(tmp_path / "b")
    with pytest.raises(BadBackup, match="not empty"):
        Service.restore(tmp_path / "b", tmp_path / "a")
    nina.close()
    for name in ("nina.db", "files"):
        path = tmp_path / "b" / name if name == "nina.db" else next((tmp_path / "b" / "files").iterdir())
        good = path.read_bytes()
        path.write_bytes(good[:-1] + bytes([good[-1] ^ 1]))
        with pytest.raises(BadBackup, match="damaged"):
            Service.restore(tmp_path / "b", tmp_path / "c")
        path.write_bytes(good)
    assert sorted(p.name for p in tmp_path.iterdir()) == ["a", "b"]
    Service.restore(tmp_path / "b", tmp_path / "c")
    assert Store(tmp_path / "c").documents("ana")


def test_two_clean_ups_at_once_both_say_that_nothing_is_left(tmp_path):
    """The server's worker tidies too, at the same moment as a request that deletes."""
    nina, worker = make_service(tmp_path), make_service(tmp_path)
    for n in range(15):
        add(nina, f"{SECRET} {n}", name="secret.pdf")
        both, real = threading.Barrier(2), nina.store.tidy

        def together():
            both.wait(10)
            return real()
        nina.store.tidy = together
        said = []
        doc = paper(nina)
        other = threading.Thread(target=lambda: (both.wait(10), said.append(worker.tidy())))
        other.start()
        receipt = nina.delete(doc, "ana")
        other.join()
        nina.store.tidy = real
        assert receipt.erased and receipt.files == 1 and said == [True]
        assert traces(tmp_path) == []
    nina.close(), worker.close()
