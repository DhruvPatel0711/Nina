import time

import pytest
from fastapi.testclient import TestClient

from engine.api import create_app
from engine.core.models import ModelError
from fakes import PDF, make_service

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
    assert set(mine) == {"doc_id", "filename", "data_class", "ingested_at", "job_id", "state", "stage", "error"}
    assert mine["filename"] == 'h\u00e9ron "1".pdf' and mine["state"] == "queued"
    got = api.get(f"/documents/{mine['doc_id']}/file")
    assert got.content == body and got.headers["content-type"] == "application/pdf"
    assert got.headers["content-disposition"].startswith("inline")
    theirs, missing = api.get(f"/documents/{secret}/file"), api.get("/documents/none/file")
    assert theirs.status_code == missing.status_code == 404 and theirs.json() == missing.json()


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
