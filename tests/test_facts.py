import json

import pytest

from engine.core.contracts import Access, DataClass, Memory, SourceRef, TurnLocator
from engine.core.models import ModelClient, ModelError
from engine.memory import facts
from engine.memory.facts import Fact
from eval import facts as ev
from eval.memory import _when

WHEN = _when("2023/05/20 (Sat) 12:00")
PUBLIC = DataClass.PUBLIC


class Says(ModelClient):
    def __init__(self, *replies):
        super().__init__()
        self.replies, self.read = list(replies), []

    def chat(self, system, user, schema, data_class, task="answer"):
        self.read.append(user)
        got = self.replies.pop(0)
        if isinstance(got, Exception):
            raise got
        return {"facts": got}


def fact(text, *notes, about=()):
    return {"text": text, "about": list(about), "notes": list(notes)}


def test_the_model_picks_numbers_and_an_invented_number_leads_nowhere():
    models = Says([fact("Ana swims.", 1, 7, about=["Ana "]), fact("Out of nothing.", 9), fact(" ", 1), fact("Ana reads.", 2, 2)])
    got = facts.extract(models, [("a", "2024-01-01", "I swim"), ("", "", "a reply"), ("b", "2024-01-01", "I read")], PUBLIC)
    assert [(f.text, f.about, f.notes) for f in got] == [("Ana swims.", ["ana"], ["a"]), ("Ana reads.", [], ["b"])]
    assert "[1] (2024-01-01) I swim\n- a reply\n[2] (2024-01-01) I read" in models.read[0]


def test_a_link_brings_in_a_fact_the_question_does_not_resemble():
    known = [Fact(text="q", about=["ana"], notes=["a"]), Fact(text="r", about=["ana"], notes=["b"]), *(Fact(text="x", about=[f"n{n}"], notes=[f"x{n}"]) for n in range(40))]
    likeness = [0.9, 0.0, *(0.3 - n / 1000 for n in range(40))]
    alone, with_links = facts.closest(likeness), facts.linked(known, [str(n) for n in range(42)], likeness)
    assert 1 not in alone and 1 in with_links and with_links[0] == 0
    assert facts.notes_of(known, [1, 0, 1]) == ["b", "a"]
    assert facts.linked(known, ["s"] * 42, [-1.0] * 42) == facts.closest([-1.0] * 42)  # Nothing resembles the question.


def test_a_reply_that_was_cut_off_is_tried_again_in_halves():
    cut = ModelError("the model's reply was not valid JSON (stopped by: length)")
    lines = [("a", "d", "1"), ("", "", "reply"), ("b", "d", "2")]
    assert [(f.text) for f in ev.take_out(Says(cut, [fact("one", 1)], [fact("two", 1)]), lines)[0]] == ["one", "two"]
    assert ev.take_out(Says(cut, cut, [fact("two", 1)]), lines)[1] == 1
    with pytest.raises(ModelError):  # Ollama did not answer. That is no reply without facts.
        ev.take_out(Says(ModelError("Ollama did not answer")), lines)


def note(n, text, session="s1", turn=None):
    turn = n if turn is None else turn
    return Memory(memory_id=f"u-{n}", type="episodic", content=text, learned_at=WHEN, valid_from=WHEN, confidence=1, access=Access(owner_id="u", data_class=PUBLIC),
                  sources=[SourceRef(doc_id=f"d{n}", version="1", snippet=text, locator=TurnLocator(session_id=session, turn=turn))])


def test_groups_keep_conversations_apart_and_replies_short():
    talk = [note(10, "second session", "s2"), note(0, "hello"), note(1, "Nina answered: " + "x" * 900), note(2, "rest of the long reply", turn=1), note(3, "long note"), note(4, "its second part", turn=3), *(note(n, "more", "s3") for n in range(11, 25))]
    got = ev.groups(talk)
    assert [(g["session"], [i for i, _, _ in g["lines"]]) for g in got][:2] == [("s1", ["u-0", "", "u-3", "u-4"]), ("s2", ["u-10"])]
    assert len(got[0]["lines"][1][2]) == ev.REPLY and [len(g["lines"]) for g in got[2:]] == [12, 2]
    assert ev.groups([note(0, "Nina answered: only a reply")]) == []


@pytest.fixture
def run(tmp_path, monkeypatch):
    """Forty notes of each user. The present order puts the evidence ninth, or 15th for every third user; a fact leads straight to it.
    The note says "grey bird" and only the fact says "heron"."""
    asked, texts, looked, kept = {}, [], {}, {}
    for bench in ev.BENCHES:
        store = ev.Store(tmp_path / f"memory-{bench}-dev")
        for u in range(12):
            for n in range(40):
                m = note(n, f"{'grey bird' if n == 39 else 'plain'} {n}")
                store.save_memory(m.model_copy(update={"memory_id": f"{u}-{n}", "access": Access(owner_id=str(u), data_class=PUBLIC)}), "embeddinggemma", b"\0" * 768 * 4)
        store.close()
        asked[bench] = {f"q{u}": {"history": str(u), "group": str(u), "question": "where is the heron?", "evidence": ["d39"], "refuse": False} for u in range(12)}
        for u, q in enumerate(asked[bench]):
            place = 8 if u % 3 else 14
            order = [*range(place), 39, *range(place, 39)]
            looked[f"{bench}/{q}"] = {"question": "where is the heron?", "texts": order}
            kept[f"{bench}/{q}"] = [f"d{n}" for n in order]
    texts = [f"{'grey bird' if n == 39 else 'plain'} {n}" for n in range(40)]
    look = tmp_path / "look"
    look.mkdir()
    (look / "package.json").write_text(json.dumps({"texts": texts, "questions": looked}), encoding="utf-8")
    (look / "kept.json").write_text(json.dumps({"places": kept}), encoding="utf-8")
    for name, value in {"WORK": tmp_path, "LOOK": look, "HERE": look / "facts", "CLOUD": look / "facts", "ready": lambda models: None}.items():
        monkeypatch.setattr(ev, name, value)
    monkeypatch.setattr(ev.memory, "questions", lambda bench, split, sample=True: asked[bench])
    monkeypatch.setattr(ModelClient, "_digest", lambda self, model: "one")
    import struct
    monkeypatch.setattr(ModelClient, "embed", lambda self, ts, task, dc: [struct.pack("<768f", float("heron" in t), 0.1, *[0.0] * 766) for t in ts])
    read = []

    def chat(self, system, user, schema, data_class, task="answer"):
        read.append(user)
        return {"facts": [fact(line.split(") ", 1)[1].replace("grey bird", "heron"), int(line[1:line.index("]")])) for line in user.splitlines()[1:]]}
    monkeypatch.setattr(ModelClient, "chat", chat)
    return look / "facts", read


def test_the_whole_way_from_the_package_to_the_verdict(run):
    pytest.importorskip("numpy")
    folder, read = run
    body = ev.pack()
    assert b"evidence" not in body and b"refuse" not in body
    ev.run()
    assert len(read) == 36 * 4  # Forty notes are read in four groups.
    whole = [(folder / f).read_text(encoding="utf-8") for f in ("facts.jsonl", "orders.jsonl")]
    (folder / "facts.jsonl").write_text(whole[0][:-9], encoding="utf-8")  # Stopped while it wrote a line.
    with pytest.raises(json.JSONDecodeError):
        ev.judge()
    ev.run()
    assert len(read) == 36 * 4 + 1 and (folder / "orders.jsonl").read_text(encoding="utf-8") == whole[1]
    got = ev.judge()
    assert got["passed"] == {"facts": True, "links": False}  # The links find nothing more here.
    assert got["summary"]["oracle"]["old"]["mean"] == 0.6667 and got["summary"]["oracle"]["facts"]["mean"] == 0.3333
    assert got["cost"]["facts"] == 36 * 40
    rows = (folder / "orders.jsonl").read_text(encoding="utf-8").splitlines()
    same = [json.loads(rows[0]), *(json.loads(r) | {"own_words": json.loads(r)["facts"]} for r in rows[1:])]
    (folder / "orders.jsonl").write_text("\n".join(map(json.dumps, same)), encoding="utf-8")
    assert not ev.judge()["passed"]["facts"]  # The user's own words do as well, so the facts add nothing.


def test_a_run_that_finds_no_facts_stops_early(run, monkeypatch):
    monkeypatch.setattr(ev, "FIRST", 10)
    monkeypatch.setattr(ModelClient, "chat", lambda *a, **k: {"facts": []})
    ev.pack()
    with pytest.raises(SystemExit, match="gave no fact"):
        ev.run()
