import json
import ssl

import httpx
import pytest

from engine.core import models
from engine.core.contracts import DataClass
from engine.core.models import Busy, CloudModels, ModelClient, ModelError
from engine.core.routing import PrivacyError


def client(handler, provider="ollama"):
    m = ModelClient()
    m.provider = provider
    m.http = httpx.Client(base_url="http://127.0.0.1:1", transport=httpx.MockTransport(handler))
    return m


def test_private_data_never_leaves_for_a_cloud_provider():
    sent = []
    m = client(lambda r: sent.append(r) or httpx.Response(200, json={}), provider="groq")
    for call in (lambda: m.embed(["x"], "search_query", DataClass.PRIVATE), lambda: m.chat("s", "u", {}, DataClass.PRIVATE)):
        with pytest.raises(PrivacyError):
            call()
    assert not sent


@pytest.mark.parametrize("kw", [{"base_url": "http://example.com:11434"}, {"base_url": "http://127.0.0.1.example.com"},
                                {"chat_model": "big-model:120b-cloud"}])
def test_ollama_must_really_be_local(kw):
    with pytest.raises(PrivacyError):
        ModelClient(**kw)


@pytest.mark.parametrize("response", [httpx.Response(400, json={"error": "too long"}),
                                      httpx.Response(200, json={"message": {"content": '{"cut'}, "done_reason": "length"})])
def test_bad_replies_become_model_errors(response):
    with pytest.raises(ModelError):
        client(lambda r: response).chat("s", "u", {}, DataClass.PUBLIC)


def test_ollama_down_is_a_model_error():
    def refuse(request):
        raise httpx.ConnectError("refused")
    with pytest.raises(ModelError, match="Is it running"):
        client(refuse).embed(["x"], "search_query", DataClass.PUBLIC)


def cloud(monkeypatch, handler):
    monkeypatch.setenv("GROQ_API_KEY", "test-only")
    m = CloudModels("groq", "some-model")
    m.http = httpx.Client(base_url="http://127.0.0.1:1", transport=httpx.MockTransport(handler), headers=m.http.headers)
    return m


def test_cloud_answers_public_data_only_and_embeds_nothing(monkeypatch):
    sent = []
    m = cloud(monkeypatch, lambda r: sent.append(r) or httpx.Response(200, json={
        "choices": [{"message": {"content": '{"a": 1}'}}], "usage": {"prompt_tokens": 9, "completion_tokens": 4}}))
    with pytest.raises(PrivacyError):
        m.chat("s", "u", {}, DataClass.PRIVATE)
    with pytest.raises(ModelError):
        m.embed(["x"], "search_query", DataClass.PUBLIC)
    assert not sent
    assert m.chat("s", "u", {}, DataClass.PUBLIC) == {"a": 1} and (m.calls[0].tokens_in, m.calls[0].tokens_out) == (9, 4)


def test_an_overloaded_provider_counts_as_busy_so_the_run_waits(monkeypatch):
    with pytest.raises(Busy):
        cloud(monkeypatch, lambda r: httpx.Response(503, text="overloaded")).chat("s", "u", {}, DataClass.PUBLIC)


def test_cloud_limit_says_how_long_to_wait(monkeypatch):
    with pytest.raises(Busy) as ex:
        cloud(monkeypatch, lambda r: httpx.Response(429, headers={"retry-after": "7.5"}, text="slow down")).chat("s", "u", {}, DataClass.PUBLIC)
    assert ex.value.wait == 7.5


def test_cloud_needs_a_key(monkeypatch):
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    with pytest.raises(ModelError, match="GEMINI_API_KEY"):
        CloudModels("gemini", "m")


def test_the_reranker_scores_are_the_share_of_yes():
    sent, tops = [], [[("yes", -0.1), ("no", -2.3)], [("no", -0.01), (" no", -9.0)], [("Yes", -0.1)]]

    def handler(request):
        sent.append(json.loads(request.content))
        return httpx.Response(200, json={"response": "", "prompt_eval_count": 90, "logprobs": [{"top_logprobs": [{"token": t, "logprob": p} for t, p in tops[len(sent) - 1]]}]})
    m = client(handler)
    first, second = m.rerank("What {is} this?", ["A <text>.", "Other"], DataClass.PRIVATE)
    assert first == pytest.approx(0.9, abs=0.001) and second < 0.001  # "yes" is not listed, so it is as unlikely as the last one that is.
    assert "<Query>: What {is} this?\n\n<Document>: A <text>.<|im_end|>" in sent[0]["prompt"] and sent[0]["raw"]
    with pytest.raises(ModelError):  # Neither "yes" nor "no": the model is not the reranker.
        m.rerank("q", ["a"], DataClass.PRIVATE)


def test_word_matching_adds_up_the_closest_word_of_each_word(monkeypatch):
    np = pytest.importorskip("numpy")
    m = ModelClient()
    vectors = {"q": [[1, 0], [0, 1]], "both": [[0, 1], [1, 0], [0, 1]], "half": [[1, 0]]}
    monkeypatch.setattr(m, "word_vectors", lambda texts, query, dc: [np.array(vectors[t], dtype=float) for t in texts])
    assert m.match("q", ["half", "both"], DataClass.PRIVATE) == [1.0, 2.0]


def test_certificates_are_read_once_and_still_checked(monkeypatch):
    models.certificates.cache_clear()
    read, real = [], httpx.create_ssl_context
    monkeypatch.setattr(httpx, "create_ssl_context", lambda **kw: read.append(kw) or real(**kw))
    models.ModelClient(), models.ModelClient()
    assert read == [{"trust_env": False}]
    assert models.certificates().verify_mode == ssl.CERT_REQUIRED and models.certificates().check_hostname
