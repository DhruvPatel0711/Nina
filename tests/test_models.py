import httpx
import pytest

from engine.core.contracts import DataClass
from engine.core.models import ModelClient, ModelError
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
