import json
import random

import pytest
from fakes import make_service

from engine.core.contracts import DataClass
from engine.memory import notes
from eval import corpus, memory
from eval import second_look as look


@pytest.fixture
def bench(tmp_path, monkeypatch):
    """Twelve papers and twelve histories. For half of them the right text is first, for the others it is found but not read."""
    monkeypatch.setattr(look, "LOOK", tmp_path)
    monkeypatch.setattr(corpus, "questions", lambda split: {f"p{n}": {"doc": f"d{n}", "section": 7} for n in range(12)})
    monkeypatch.setattr(memory, "questions", lambda b, split, sample: {f"{b}{n}": {"group": f"h{n}", "evidence": ["e"], "refuse": n == 11} for n in range(12)})
    places = {f"papers/p{n}": [[f"d{n}", s] for s in ([7, *range(10, 39)] if n % 2 else [*range(10, 39), 7])] for n in range(12)}
    places |= {f"{b}/{b}{n}": ["e", *(f"x{i}" for i in range(49))] if n % 2 else [*(f"x{i}" for i in range(49)), "e"] for b in ("oracle", "s", "locomo") for n in range(12)}
    (tmp_path / "kept.json").write_text(json.dumps({"package": "abc", "places": places}), encoding="utf-8")

    def scores(best, other=random.Random(1).random, package="abc", leave_out=None):
        rows = [{"q": q, "scores": [1.0 if p == best(p) else other() for p in ps], "seconds": 1, "tokens": 9} for q, ps in places.items() if q != leave_out]
        (tmp_path / "rerank.jsonl").write_text("\n".join(map(json.dumps, [{"package": package, "method": "rerank"}, *rows])) + "\n", encoding="utf-8")
    return scores


def right(p):
    return "e" if isinstance(p, str) else [p[0], 7]


def test_a_method_that_puts_the_right_text_first_passes(bench):
    bench(right)
    got = look.judge("rerank")
    assert got["passed"] == {"papers": True, "notes": True}
    assert got["summary"]["papers"]["old"]["read"]["mean"] == 0.5 and got["summary"]["papers"]["gain"]["first"]["mean"] == 0.5
    assert "locomo/locomo11" not in got["scores"]  # It must be refused, so it has no evidence to find.


def test_equal_scores_change_nothing_so_the_control_stops_the_run(bench):
    bench(lambda p: None, other=float)
    with pytest.raises(SystemExit, match="control"):  # Dealing out equal scores does no harm, so the scores hold nothing.
        look.judge("rerank")


@pytest.mark.parametrize("kw, why", [({"package": "other"}, "another package"), ({"leave_out": "papers/p3"}, "did not finish")])
def test_scores_of_another_or_unfinished_run_are_refused(bench, kw, why):
    bench(right, **kw)
    with pytest.raises(SystemExit, match=why):
        look.judge("rerank")


def test_a_scorer_reorders_the_notes_before_they_are_cut(tmp_path):
    nina = make_service(tmp_path)
    for text in ("The heron eats fish.", "The heron sleeps.", "Rocks are old."):
        nina.remember(text, "ana")
    found = notes.search(nina.store, nina.models, "What does the heron eat?", "ana", DataClass.PRIVATE, k=1, scorer=lambda q, texts, dc: [float("Rocks" in t) for t in texts])
    assert [m.content for m in found] == ["Rocks are old."]


def test_a_stopped_run_goes_on_and_drops_a_line_that_was_cut_off(tmp_path, monkeypatch):
    monkeypatch.setattr(look, "LOOK", tmp_path)
    monkeypatch.setattr(look, "ready", lambda models, method: {})
    monkeypatch.setattr(look.ModelClient, "_digest", lambda self, model: "one model")
    asked = []
    monkeypatch.setattr(look.ModelClient, "rerank", lambda self, q, texts, dc: asked.append(q) or [0.5] * len(texts))
    (tmp_path / "package.json").write_text(json.dumps({"texts": ["a", "b"], "questions": {f"papers/{n}": {"question": str(n), "texts": [1, 0]} for n in range(3)}}), encoding="utf-8")
    look.score("rerank")
    out = tmp_path / "rerank.jsonl"
    whole = out.read_text(encoding="utf-8")
    out.write_text(whole[:-20], encoding="utf-8")  # Stopped while it wrote the last line.
    look.score("rerank")
    assert asked == ["0", "1", "2", "2"] and [json.loads(line).get("q") for line in out.read_text(encoding="utf-8").splitlines()] == [None, "papers/0", "papers/1", "papers/2"]
    monkeypatch.setattr(look.ModelClient, "_digest", lambda self, model: "another")
    with pytest.raises(SystemExit, match="another setup"):
        look.score("rerank")
