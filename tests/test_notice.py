import pytest

from engine.core.contracts import DataClass
from engine.core.models import ModelClient, ModelError
from engine.core import speech
from engine.memory import notes
from fakes import FakeModels


@pytest.mark.parametrize("message, kinds, text, asks", [
    ("The deadline is 4 March.", ["fact"], "The deadline is 4 March.", False),
    ("My supervisor is Dr. Rao. Who wrote paper two?", ["fact", "question"], "My supervisor is Dr. Rao.", True),
    ("I ran 5 km today, any tips?", ["fact"], "I ran 5 km today, any tips?", True),  # One sentence that does both is still asked.
    ("I use R. Summarise it. I like tables.", ["fact", "request", "fact"], "I use R. I like tables.", True),
    ("Suppose I have two arms.", ["other"], None, True),
])
def test_the_model_names_sentences_and_code_copies_the_users_words(message, kinds, text, asks):
    models = FakeModels()
    models.kinds = kinds
    got = notes.notice(models, message)
    assert (got.text, got.asks) == (text, asks)


def test_a_plain_question_about_a_paper_does_not_reach_the_model():
    models = FakeModels()
    models.kinds = ["fact"]
    assert notes.notice(models, "What does the heron eat?").text is None and not models.noticed
    assert notes.notice(models, "What did I say about herons?").text and models.noticed


@pytest.mark.parametrize("reply", [ModelError("off"), {"sentences": [{"number": 1, "kind": "secret"}]}, {}])
def test_without_a_usable_reply_nothing_is_offered_and_the_question_is_asked(monkeypatch, reply):
    def chat(*_):
        if isinstance(reply, Exception):
            raise reply
        return reply
    models = FakeModels()
    monkeypatch.setattr(models, "chat", chat)
    got = notes.notice(models, "The deadline is 4 March.")
    assert got.text is None and got.asks


def test_speech_says_when_the_model_is_missing_or_fails(monkeypatch):
    monkeypatch.setattr(speech, "folder", lambda: None)
    with pytest.raises(ModelError, match="not on this computer"):
        ModelClient().transcribe(b"", DataClass.PRIVATE)
    monkeypatch.setattr(speech, "folder", lambda: "here")
    monkeypatch.setattr(speech, "transcribe", lambda _: 1 / 0)
    with pytest.raises(ModelError, match="ZeroDivisionError"):
        ModelClient().transcribe(b"", DataClass.PRIVATE)


def test_the_speech_model_is_found_also_when_papers_use_another_folder(tmp_path, monkeypatch):
    monkeypatch.setattr(speech, "find_spec", lambda _: True)
    monkeypatch.setattr(speech.Path, "home", lambda: tmp_path)
    monkeypatch.setenv("HF_HOME", str(tmp_path / "papers"))  # As the first import of a paper leaves it.
    at = tmp_path / ".cache/huggingface/hub/models--istupakov--parakeet-tdt-0.6b-v2-onnx/snapshots/abc"
    at.mkdir(parents=True)
    for name in speech.FILES[1:]:
        (at / name).touch()
    assert speech.folder() is None  # A download that stopped halfway does not count.
    (at / speech.FILES[0]).touch()
    assert speech.folder() == at
