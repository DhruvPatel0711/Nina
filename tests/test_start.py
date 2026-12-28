import json
import os
import socket

import httpx
import pytest
from fastapi.testclient import TestClient

from engine import start
from engine.api import create_app
from engine.core.models import ModelClient
from fakes import make_service


def ollama(have: list[str], lines=()):
    asked = []

    def reply(request):
        if request.url.path == "/api/tags":
            return httpx.Response(200, json={"models": [{"name": n, "digest": "d"} for n in have]})
        asked.append(json.loads(request.content)["model"])
        return httpx.Response(200, text="\n".join(map(json.dumps, lines)))
    models = ModelClient()
    models.http = httpx.Client(base_url="http://127.0.0.1", transport=httpx.MockTransport(reply))
    return models, asked


def test_only_missing_models_are_fetched_and_progress_is_told():
    said = []
    models, asked = ollama(["qwen3:4b-instruct"], [{"status": "x"}, {"total": 10**9, "completed": 10**8}, {"total": 10**9, "completed": 10**8}, {"total": 10**9, "completed": 10**9}, {"status": "success"}])
    start.get_models(models, said.append)
    assert asked == ["embeddinggemma"] and [s.strip() for s in said[1:]] == ["10%", "100%"]
    models, asked = ollama(["qwen3:4b-instruct", "embeddinggemma:latest"])
    start.get_models(models, said.append)
    assert not asked


def test_no_ollama_and_a_failed_download_say_what_to_do():
    models, _ = ollama([], [{"error": "disk full"}])
    with pytest.raises(start.NotReady, match="disk full"):
        start.get_models(models, lambda _: None)

    def refuse(request):
        raise httpx.ConnectError("no")
    models.http = httpx.Client(base_url="http://127.0.0.1", transport=httpx.MockTransport(refuse))
    models._digests.clear()
    with pytest.raises(start.NotReady, match="ollama.com"):
        start.get_models(models)


def test_the_page_is_built_again_only_after_a_change(tmp_path, monkeypatch):
    front, summary = tmp_path / "frontend", tmp_path / "eval/results/stage3/summary.json"
    for file in (front / "src/a.ts", front / "index.html", front / "package-lock.json", summary):
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_text("x")
    monkeypatch.setattr(start, "FRONTEND", front)
    monkeypatch.setattr(start, "PAGE", front / "dist")
    assert not start.built()
    page = front / "dist/index.html"
    page.parent.mkdir()
    page.write_text("x")
    for changed in (front / "src/a.ts", summary):
        os.utime(page, (2e9, 2e9))
        assert start.built()
        os.utime(changed, (2.1e9, 2.1e9))
        assert not start.built()
        os.utime(changed, (1e9, 1e9))


def test_a_port_in_use_is_named_before_anything_is_downloaded():
    with socket.create_server(("127.0.0.1", 0)) as other:
        port = other.getsockname()[1]
        with pytest.raises(start.NotReady, match=f"Port {port} is in use.*--port {port + 1}"):
            start.prepare(port)


def test_the_server_gives_the_page_and_answers_under_api(tmp_path):
    page = tmp_path / "dist"
    page.mkdir()
    (page / "index.html").write_text("<title>Nina</title>")
    (page / "worker.mjs").write_text("1")
    api = TestClient(create_app(lambda: make_service(tmp_path / "data"), page), base_url="http://127.0.0.1")
    assert "Nina" in api.get("/").text and api.get("/api/documents").json() == api.get("/documents").json() == []
    assert api.get("/worker.mjs").headers["content-type"].startswith("text/javascript")
    assert api.get("/../fakes.py").status_code == 404
    assert api.get("/", headers={"host": "evil.example"}).status_code == 400
    assert api.get("/api/documents", headers={"origin": "https://evil.example"}).status_code == 403
