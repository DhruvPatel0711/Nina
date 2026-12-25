import json

import pytest

from engine.core.contracts import Access, DataClass, Memory
from engine.core.models import ModelClient
from engine.memory.notes import said
from engine.rag import answer as rag
from eval import look_answers as la
from eval.memory import _when

WHEN = _when("2023/05/20 (Sat) 02:21")


def bundle(question: str, note: str):
    m = Memory(memory_id=note, type="episodic", content=note, sources=[said(note)], learned_at=WHEN, valid_from=WHEN, confidence=1, access=Access(owner_id="u", data_class=DataClass.PUBLIC))
    return rag.assemble(question, "u", [], [m])


@pytest.fixture
def run(tmp_path, monkeypatch):
    """Forty questions to answer and ten to refuse. The old notes hold the answer for the first ten only, the new ones for thirty."""
    asked = {f"sample/oracle/{n}": {"group": str(n), "bench": "oracle", "kind": "k", "question": f"q{n}", "gold": f"heron{n}x", "refuse": n >= 40, "today": WHEN, "evidence": []} for n in range(50)}
    monkeypatch.setattr(la, "LOOK", tmp_path)
    monkeypatch.setattr(la, "CLOUD", tmp_path / "answers-rerank")
    monkeypatch.setattr(la, "chosen", lambda: asked)
    monkeypatch.setattr(la, "unseen", dict)
    monkeypatch.setattr(la, "scorer", lambda method: "the new order")
    monkeypatch.setattr(la, "contexts", lambda a, m, scorer=None: {q: bundle(i["question"], f"heron{n}x" if n < (30 if scorer else 10) else "nothing") for n, (q, i) in enumerate(a.items())})
    monkeypatch.setattr(la, "BEFORE", {"right": 10, "refused": 10})
    monkeypatch.setattr(ModelClient, "_digest", lambda self, model: "one model")
    asked_of = []

    def model(self, path, data_class, body, task="answer", save=True):
        asked_of.append(body)
        note = body["messages"][1]["content"].split("\n")[3]
        good = note.startswith("heron")
        got = {"message": {"content": json.dumps({"supported": good, "answer": note if good else "", "passages": [1] if good else []})}, "prompt_eval_count": 9}
        self._log(task, body["model"], got, 1.0)
        return got
    monkeypatch.setattr(ModelClient, "_post", model)
    monkeypatch.setattr(la.Saved, "_post", model)
    return tmp_path / "answers-rerank", asked_of


def cloud(folder):
    body = la.pack("rerank")
    assert b"gold" not in body
    la.ask()


def test_the_same_request_is_asked_once_and_the_judge_reads_every_reply(run):
    folder, asked_of = run
    cloud(folder)
    assert len(asked_of) == 50 + 50 + 20  # The check on this computer reads 50 saved replies; 20 of the new side's requests are new.
    got = la.judge("rerank")
    assert got["keep"] and got["old_side"]["in_the_cloud"] == {"right": 10, "refused": 10}
    assert got["summary"]["right_when_it_should_answer"]["new"] == 30


def test_a_stopped_run_goes_on_and_an_unfinished_one_has_no_verdict(run):
    folder, asked_of = run
    cloud(folder)
    out = folder / "replies.jsonl"
    whole = out.read_text(encoding="utf-8")
    out.write_text(whole[:-20], encoding="utf-8")  # Stopped while it wrote the last line.
    before = len(asked_of)
    la.ask()
    assert len(asked_of) == before + 1 and out.read_text(encoding="utf-8") == whole
    out.write_text("\n".join(whole.splitlines()[:-1]) + "\n", encoding="utf-8")
    with pytest.raises(SystemExit, match="1 requests have no reply"):
        la.judge("rerank")


def test_another_setup_in_the_cloud_gives_no_verdict(run, monkeypatch):
    cloud(run[0])
    monkeypatch.setattr(la, "BEFORE", {"right": 21, "refused": 10})
    with pytest.raises(SystemExit, match="not the same setup"):
        la.judge("rerank")


def test_scores_belong_to_exactly_the_texts_they_were_given_to(tmp_path, monkeypatch):
    monkeypatch.setattr(la, "LOOK", tmp_path)
    (tmp_path / "package.json").write_text(json.dumps({"texts": ["a", "b"], "questions": {"oracle/1": {"question": "q", "texts": [1, 0]}}}), encoding="utf-8")
    head = {"package": la.hashlib.sha256((tmp_path / "package.json").read_bytes()).hexdigest()}
    (tmp_path / "rerank.jsonl").write_text(json.dumps(head) + "\n" + json.dumps({"q": "oracle/1", "scores": [0.9, 0.1]}) + "\n", encoding="utf-8")
    score = la.scorer("rerank")
    assert score("q", ["b", "a"], DataClass.PUBLIC) == [0.9, 0.1]
    with pytest.raises(KeyError):
        score("q", ["a", "b"], DataClass.PUBLIC)
