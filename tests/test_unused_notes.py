import json
import struct

import pytest

from engine.core.contracts import Access, DataClass, Memory
from engine.core.models import RERANKER, ModelClient
from engine.core.store import DIMENSIONS, Store
from engine.memory.notes import said
from eval import unused_notes as un
from eval.memory import _when

WHEN = _when("2023/05/20 (Sat) 23:50")
VECTOR = struct.pack(f"<{DIMENSIONS}f", 1.0, *[0.0] * (DIMENSIONS - 1))


@pytest.fixture
def run(tmp_path, monkeypatch):
    """Each user has 12 notes. The search puts the one with the answer last, so only the new order reads it."""
    asked = {}
    for bench in un.BENCHES:
        store = Store(tmp_path / f"memory-{bench}-dev")
        for n in range(15):
            user, refuse = f"{bench}{n}", n >= 10
            asked[f"new/{bench}/{n}"] = {"group": user, "history": user, "bench": bench, "kind": "k", "question": f"q{n}", "gold": f"heron{n}x", "refuse": refuse, "today": WHEN if bench == "oracle" else None, "evidence": [f"{user}-11"]}
            for k in range(12):
                text = f"heron{n}x" if k == 11 and not refuse else f"nothing {k}"
                store.save_memory(Memory(memory_id=f"{user}-{k:02}", type="episodic", content=text, sources=[said(text).model_copy(update={"doc_id": f"{user}-{k}"})], learned_at=WHEN, valid_from=WHEN, confidence=1,
                                         access=Access(owner_id=user, data_class=DataClass.PUBLIC)), "embeddinggemma", VECTOR)
        store.close()
    (tmp_path / "results").mkdir()
    (tmp_path / "results/look-rerank.json").write_text(json.dumps({"model": "x" * 12}), encoding="utf-8")
    for name, value in {"WORK": tmp_path, "HERE": tmp_path / "unused", "CLOUD": tmp_path / "unused", "RESULTS": tmp_path / "results", "fresh": lambda: asked}.items():
        monkeypatch.setattr(un, name, value)
    monkeypatch.setattr(un, "ready", lambda models, method: {})
    monkeypatch.setattr(ModelClient, "_digest", lambda self, model: "x" * 64)
    monkeypatch.setattr(ModelClient, "embed", lambda self, texts, task, data_class: [VECTOR] * len(texts))
    monkeypatch.setattr(ModelClient, "rerank", lambda self, question, texts, data_class: [float(t.startswith("heron")) for t in texts])
    answered = []

    def model(self, path, data_class, body, task="answer", save=True):
        assert body["model"] != RERANKER
        answered.append(body)
        found = [t for t in body["messages"][1]["content"].split() if t.startswith("heron")]
        got = {"message": {"content": json.dumps({"supported": bool(found), "answer": "".join(found), "passages": [1] if found else []})}, "prompt_eval_count": 9}
        self._log(task, body["model"], got, 1.0)
        return got
    monkeypatch.setattr(ModelClient, "_post", model)
    monkeypatch.setenv("TZ", "UTC")  # run() changes it, and this puts it back.
    return tmp_path / "unused", answered


def test_the_whole_way_from_the_package_to_the_verdict(run):
    folder, answered = run
    body, stores = un.pack()
    assert b"gold" not in body and b"refuse" not in body and b"evidence" not in body and len(stores) == 2
    un.run()
    assert len(answered) == 20 * 2 + 10  # Where both sides read the same notes, the model is asked once.
    got = un.judge()
    assert got["keep"] and got["same_notes"] == 10 and got["all_evidence_read"] == {"old": 0, "new": 20}
    assert (got["summary"]["right_when_it_should_answer"]["old"], got["summary"]["right_when_it_should_answer"]["new"]) == (0, 20)


def test_a_stopped_run_goes_on_and_an_unfinished_one_has_no_verdict(run):
    folder, answered = run
    un.pack()
    un.run()
    out = folder / "results.jsonl"
    whole, before = out.read_text(encoding="utf-8"), len(answered)
    out.write_text(whole[:-20], encoding="utf-8")  # Stopped while it wrote the last line.
    with pytest.raises(json.JSONDecodeError):
        un.judge()
    un.run()
    assert out.read_text(encoding="utf-8") == whole and before < len(answered) <= before + 2
    out.write_text("\n".join(whole.splitlines()[:-1]) + "\n", encoding="utf-8")
    with pytest.raises(SystemExit, match="1 questions have no result"):
        un.judge()


def test_no_verdict_if_the_prompts_differ_from_those_answered(run, monkeypatch):
    un.pack()
    un.run()
    monkeypatch.setattr(un.rag, "NOTES", 9)
    with pytest.raises(SystemExit, match="requests have no reply"):
        un.judge()


def test_the_time_zone_is_written_as_linux_reads_it():
    assert un.clock()[:4] in ("LOC-", "LOC+") and len(un.clock()) == 9
