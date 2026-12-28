import time

import pytest
from fastapi.testclient import TestClient

from engine.api import create_app
from engine.core.models import ModelError
from fakes import PDF, make_service, office

REPLY = {"supported": True, "answer": "Fish.", "passages": [1]}


@pytest.fixture
def api(tmp_path):
    with TestClient(create_app(lambda: make_service(tmp_path, REPLY)), base_url="http://127.0.0.1") as c:
        yield c


def test_upload_to_cited_answer(api):
    r = api.post("/documents", files={"file": ("a.pdf", PDF + b"\nThe heron eats fish.")}, data={"data_class": "public"})
    assert r.status_code == 202
    for _ in range(100):
        job = api.get(f"/jobs/{r.json()['job_id']}").json()
        if job["state"] == "done":
            break
        time.sleep(0.1)
    assert list(job["finished_stages"]) == ["parse", "chunk", "embed", "index"]
    assert api.post("/search", json={"query": "heron"}).json()[0]["chunk"]["text"] == "The heron eats fish."
    got = api.post("/ask", json={"question": "What does the heron eat?"}).json()
    assert got["answer"]["text"] == "Fish." and got["answer"]["citations"][0]["locator"]["page"] == 1


def test_library_and_file_hide_other_users_documents(tmp_path):
    nina = make_service(tmp_path)
    body = PDF + b"\nThe heron eats fish.\r\n"
    nina.ingest(body, 'h\u00e9ron "1".pdf', "local")
    nina.ingest(PDF + b"\nSecret.", "secret.pdf", "ben")
    secret = nina.documents("ben")[0]["doc_id"]
    nina.close()
    api = TestClient(create_app(lambda: make_service(tmp_path)), base_url="http://127.0.0.1")  # No worker without "with".
    [mine] = api.get("/documents").json()
    assert set(mine) == {"doc_id", "filename", "media_type", "data_class", "ingested_at", "job_id", "state", "stage", "error"}
    assert mine["filename"] == 'h\u00e9ron "1".pdf' and mine["state"] == "queued"
    got = api.get(f"/documents/{mine['doc_id']}/file")
    assert got.content == body and got.headers["content-type"] == "application/pdf"
    assert got.headers["content-disposition"].startswith("inline")
    for what in ("file", "text"):
        theirs, missing = api.get(f"/documents/{secret}/{what}"), api.get(f"/documents/none/{what}")
        assert theirs.status_code == missing.status_code == 404 and theirs.json() == missing.json()


def test_an_office_file_is_shown_as_text_and_never_opened_by_the_browser(tmp_path):
    nina = make_service(tmp_path)
    doc_id = nina.finish(nina.ingest(office("word/document.xml"), "a.docx", "local"), "local")["doc_id"]
    nina.close()
    api = TestClient(create_app(lambda: make_service(tmp_path)), base_url="http://127.0.0.1")
    assert [b["text"] for b in api.get(f"/documents/{doc_id}/text").json()] == ["An office file."]
    got = api.get(f"/documents/{doc_id}/file")
    assert got.headers["content-disposition"].startswith("attachment") and got.headers["x-content-type-options"] == "nosniff"
    assert "wordprocessingml" in got.headers["content-type"]


def test_bad_requests(api):
    assert api.post("/documents", files={"file": ("a.txt", b"hello")}).status_code == 422
    assert api.post("/ask", json={"question": ""}).status_code == 422
    assert api.get("/jobs/none").status_code == 404


def test_other_websites_are_refused(api):
    assert api.post("/ask", json={"question": "x"}, headers={"origin": "https://evil.example"}).status_code == 403
    assert api.post("/ask", json={"question": "x"}, headers={"host": "evil.example"}).status_code == 400
    assert api.post("/ask", json={"question": "x"}, headers={"origin": "http://localhost:5173"}).status_code == 200


def test_model_failure_is_a_clear_error(tmp_path):
    def broken():
        s = make_service(tmp_path)

        def fail(*_):
            raise ModelError("Ollama did not answer")
        s.models.embed = fail
        return s
    r = TestClient(create_app(broken), base_url="http://127.0.0.1").post("/ask", json={"question": "x"})
    assert r.status_code == 502 and "Ollama" in r.json()["detail"]


def test_a_note_is_checked_then_saved_then_forgotten(api):
    old = api.post("/memories", json={"text": "I like tea."}).json()
    seen = api.post("/memories/check", json={"text": "I prefer coffee."}).json()
    assert [m["memory_id"] for m in seen["near"]] == [old["memory_id"]] and len(api.get("/memories").json()) == 1
    r = api.post("/memories", json={"text": "I prefer coffee.", "action": "supersede", "memory_id": old["memory_id"]})
    assert r.status_code == 201 and r.json()["supersedes"] == old["memory_id"]
    assert [bool(m["valid_to"]) for m in api.get("/memories").json()] == [False, True]
    again = api.post("/memories", json={"text": "Water.", "action": "supersede", "memory_id": old["memory_id"]})
    assert again.status_code == 422 and "closed" in again.json()["detail"]
    assert api.post("/memories", json={"text": "x", "action": "delete"}).status_code == 422
    assert api.delete(f"/memories/{old['memory_id']}").json() == {"removed": {"memory_vectors": 1, "memory_words": 1, "memories": 1}, "files": 0, "erased": True}
    assert api.delete(f"/memories/{old['memory_id']}").status_code == 404


def test_a_deleted_paper_is_gone_and_other_users_papers_cannot_be_deleted(tmp_path):
    nina = make_service(tmp_path)
    nina.ingest(PDF + b"\nMine.", "mine.pdf", "local")
    nina.ingest(PDF + b"\nSecret.", "secret.pdf", "ben")
    mine, secret = nina.documents("local")[0]["doc_id"], nina.documents("ben")[0]["doc_id"]
    api = TestClient(create_app(lambda: make_service(tmp_path)), base_url="http://127.0.0.1")
    assert api.get(f"/documents/{mine}/file").headers["cache-control"] == "no-store"
    receipt = api.delete(f"/documents/{mine}").json()
    assert receipt["removed"]["documents"] == 1 and receipt["files"] == 1 and receipt["erased"]
    assert api.get("/documents").json() == [] and api.get(f"/documents/{mine}/file").status_code == 404
    theirs, missing = api.delete(f"/documents/{secret}"), api.delete("/documents/none")
    assert theirs.status_code == missing.status_code == 404 and theirs.json() == missing.json() and len(nina.documents("ben")) == 1
    nina.close()


def test_a_fact_in_a_message_is_offered_and_not_saved(tmp_path):
    def nina():
        s = make_service(tmp_path)
        s.models.kinds = ["fact"]
        return s
    api = TestClient(create_app(nina), base_url="http://127.0.0.1")
    assert api.post("/memories/notice", json={"question": "The deadline is 4 March."}).json() == {"text": "The deadline is 4 March.", "asks": False}
    assert api.get("/memories").json() == []


def test_a_recording_becomes_text_and_a_wrong_one_is_refused(tmp_path, monkeypatch):
    monkeypatch.setattr("engine.core.speech.folder", lambda: tmp_path)
    monkeypatch.setattr("engine.core.speech.transcribe", lambda sound: f"{len(sound)} bytes")
    api = TestClient(create_app(lambda: make_service(tmp_path)), base_url="http://127.0.0.1")
    send = lambda sound, **kw: api.post("/speech", files={"file": ("speech", sound)}, **kw)  # noqa: E731
    assert api.get("/speech").json() == {"ready": True}
    assert send(b"1234").json() == {"text": "4 bytes"}
    assert send(b"123").status_code == 422 and send(b"0" * 2 * 16000 * 62).status_code == 422
    assert send(b"1234", headers={"origin": "https://evil.example"}).status_code == 403
