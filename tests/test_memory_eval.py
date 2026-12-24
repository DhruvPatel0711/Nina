import json
from types import SimpleNamespace

import pytest

from engine.core.models import Call, ModelError
from engine.core.store import Store
from eval import memory
from eval.memory import judged, right


@pytest.mark.parametrize("gold, reply, expected", [
    ("25 minutes and 50 seconds (or 25:50)", "Your best time is 25:50.", True),
    ("25 minutes and 50 seconds (or 25:50)", "Your best time is 26:30.", False),
    ("7 days ago. 8 days (including the last day) is also acceptable.", "You ran 8 days ago.", True),
    ("7 days ago. 8 days (including the last day) is also acceptable.", "You ran 6 days ago.", False),
    ("four", "You have tried 4 Korean restaurants.", True),
    ("7 May 2023", "She went on 2023-05-07.", True),
    ("7 May 2023", "She went on 2023-05-08.", False),
    ("1,300", "You have 1300 followers.", True),
    ("the suburbs", "Rachel moved to the suburbs.", True),
    ("the suburbs", "Rachel moved to Chicago.", False),
    ("Psychology, counseling certification", "She may study psychology.", False)])
def test_an_answer_is_right_only_with_the_words_and_numbers_of_the_gold(gold, reply, expected):
    assert right(gold, reply) is expected


def test_closed_notes_are_judged_by_the_labels():
    asked = {"u": {"kind": "knowledge-update", "refuse": False, "evidence": ["s0:0", "s1:2"]}, "o": {"kind": "multi-session", "refuse": False, "evidence": ["s0:0", "s1:2"]}}
    close = lambda old, new: {"action": "supersede", "old": [old], "new": new}  # noqa: E731
    log = {"u": {"said": 4, "changes": [close("s0:0", "s1:2")]}, "o": {"said": 4, "changes": [close("s0:0", "s1:2"), close("s0:4", "s1:0")]}}
    got = judged(asked, log)
    assert (got["right"], got["false"], got["not_labelled"], got["could_be_right"]) == (1, 1, 1, 1)
    assert judged(asked, {"u": {"said": 4, "changes": [close("s1:2", "s1:4")]}})["false"] == 1  # The latest word was closed.


def test_a_date_of_the_benchmarks_is_read_in_local_time():
    assert memory._when("2023/03/10 (Fri) 22:50").strftime("%Y-%m-%d %H:%M") == "2023-03-10 22:50"
    assert memory._when("1:56 pm on 8 May, 2023").strftime("%Y-%m-%d %H:%M") == "2023-05-08 13:56"


def test_a_line_separator_inside_a_text_does_not_end_the_row(tmp_path):
    (tmp_path / "a.jsonl").write_text('{"t": "one\u2028two"}\n{"t": "three"}\n', encoding="utf-8")
    assert [r["t"] for r in memory._rows(tmp_path / "a.jsonl")] == ["one\u2028two", "three"]


def test_only_the_histories_asked_about_go_to_kaggle(tmp_path):
    import build_kaggle
    (tmp_path / "a.jsonl").write_text('{"source_id": "a", "t": "x\u2028y"}\n{"source_id": "b"}\n{"sample_id": "c"}\n', encoding="utf-8", newline="\n")
    assert build_kaggle.rows(tmp_path / "a.jsonl", {"a", "c"}) == '{"source_id": "a", "t": "x\u2028y"}\n{"sample_id": "c"}\n'
    assert not [n for n in build_kaggle.code() if n.startswith(("data/", "storage/", ".")) or "results" in n]


@pytest.mark.parametrize("reason, errors", [("the model's reply was not valid JSON (stopped by: length)", 0), ("ollama did not answer (ConnectError).", 1)])
def test_a_reply_cut_off_at_the_limit_is_a_wrong_answer_and_other_failures_are_errors(tmp_path, monkeypatch, reason, errors):
    def fail(models, *_):
        models.calls.append(Call(task="answer", model="m", seconds=1, tokens_in=10, tokens_out=1000))
        raise ModelError(reason)
    asked = {"q": {"history": "h", "group": "h", "kind": "dates", "question": "When?", "gold": "May", "refuse": False, "today": None}}
    asked["other"] = asked["q"] | {"question": "Who?"}
    said = iter([fail, lambda models, *_: (models.calls.append(Call(task="answer", model="m", seconds=1, tokens_in=10, tokens_out=9)), (SimpleNamespace(text="May", abstained=False), []))[1]])
    monkeypatch.setattr(memory, "WORK", tmp_path)
    monkeypatch.setattr(memory, "questions", lambda *_: asked)
    monkeypatch.setattr(memory, "build", lambda *_: (Store(tmp_path / "s"), {}))
    monkeypatch.setattr(memory.notes, "search", lambda *_, **__: [])
    monkeypatch.setattr(memory.rag, "answer", lambda *a: next(said)(*a))
    run, _ = memory.answers("oracle", "dev", "notes")
    assert run["summary"]["errors"] == errors
    assert run["summary"]["right_when_it_should_answer"]["mean"] == (1.0 if errors else 0.5)


def test_the_control_is_pooled_by_the_answers_given():
    from eval.stage4_gate import pooled
    said = lambda n: {"scores": {str(i): {"refuse": False, "abstained": False} for i in range(n)} | {"no": {"refuse": False, "abstained": True}}}  # noqa: E731
    runs = {("a", "notes"): said(8), ("b", "notes"): said(32), ("b", "full"): said(1)}
    assert pooled({"a-notes": 0.125, "b-notes": 0, "b-full": None}, runs) == 0.025
    assert pooled({"a-notes": 0.5, "b-notes": 0.5}, runs) == 0.5
    assert pooled({"b-full": None}, runs) == 1.0  # Nothing to compare is not a pass.


def test_parts_made_with_different_code_are_not_joined(tmp_path, monkeypatch):
    from eval import stage4_gate as gate
    monkeypatch.setattr(gate, "RESULTS", tmp_path)
    made = {"split": "dev", "commit": "a", "chat_model": "m", "embed_model": "e", "prompts": {}, "notes_read": 10, "search": {}, "controls": {}}
    for n, commit in (("1", "a"), ("2", "a")):
        (tmp_path / f"part-dev-{n}.json").write_text(json.dumps(made | {"commit": commit, "runs": {n: {}}}))
    assert gate.join("dev")["runs"] == {"1": {}, "2": {}}
    (tmp_path / "part-dev-2.json").write_text(json.dumps(made | {"commit": "b", "runs": {}}))
    with pytest.raises(SystemExit, match="commit"):
        gate.join("dev")
    for n, commit in zip("12", gate.SAME_ANSWERS):
        (tmp_path / f"part-dev-{n}.json").write_text(json.dumps(made | {"commit": commit, "runs": {}}))
    assert gate.join("dev")["part_commits"] == gate.SAME_ANSWERS
