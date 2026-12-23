import random

import httpx
import pytest

from engine.core.contracts import DataClass
from engine.core.models import ModelClient
from eval.corpus import blocks
from eval.runs import gain, interval, sham


def test_interval_draws_papers_not_questions():
    alike = [(f"p{p}", float(p % 2)) for p in range(20) for _ in range(10)]  # Ten equal answers for each paper.
    single = [(f"p{i}", v) for i, (_, v) in enumerate(alike)]
    by_paper, by_question = interval(alike), interval(single)
    assert by_paper["mean"] == by_question["mean"] == 0.5
    assert by_paper["high"] - by_paper["low"] > 2 * (by_question["high"] - by_question["low"])


def test_a_real_gain_is_kept_and_a_sham_one_is_not():
    rng = random.Random(1)
    paper = {f"q{i}": f"p{i // 8}" for i in range(320)}
    old = {q: float(rng.random() < 0.5) for q in paper}
    new = {q: max(v, float(rng.random() < 0.2)) for q, v in old.items()}
    assert gain(new, old, paper)["keep"] and not gain(old, new, paper)["keep"] and not gain(old, old, paper)["keep"]
    assert sham(new, old, paper, trials=60)["share"] < 0.12
    with pytest.raises(ValueError):
        gain({"q0": 1.0}, old, paper)


def test_benchmark_tables_are_put_where_the_text_names_them():
    section = {"section_id": 3, "text": "## 2. Results\n\nBefore.\n\n![table_0](table_0)\n\nAfter ![img-1](img-1).",
               "tables": {"table_0": "| a | b |\n| :--: | :--: |\n| 1 | 2 |"}}
    got = blocks(section)
    assert [b.kind for b in got][:4] == ["heading", "text", "table", "text"]
    assert got[2].table == [["a", "b"], ["1", "2"]] and {b.locator.index for b in got} == {3}


def test_cache_returns_the_first_reply_and_its_cost_but_never_keeps_private_input(tmp_path):
    sent = []

    def handler(request):
        if request.url.path == "/api/tags":
            return httpx.Response(200, json={"models": [{"name": "qwen3:4b", "digest": "d"}]})
        sent.append(request)
        return httpx.Response(200, json={"message": {"content": f'{{"n": {len(sent)}}}'}, "prompt_eval_count": 7, "eval_count": 2})

    def client():
        m = ModelClient(cache=tmp_path / "calls.db")
        m.http = httpx.Client(base_url="http://127.0.0.1:1", transport=httpx.MockTransport(handler))
        return m
    a, b = client(), client()
    assert a.chat("s", "u", {}, DataClass.PUBLIC) == b.chat("s", "u", {}, DataClass.PUBLIC) == {"n": 1}
    assert len(sent) == 1 and b.calls[0].cached and b.calls[0].tokens_in == 7 and b.calls[0].seconds == a.calls[0].seconds
    b.chat("changed prompt", "u", {}, DataClass.PUBLIC)
    assert len(sent) == 2
    b.chat("s", "secret", {}, DataClass.PRIVATE)
    b.chat("s", "secret", {}, DataClass.PRIVATE)
    assert len(sent) == 4 and b"secret" not in (tmp_path / "calls.db").read_bytes()


def test_marking_form_shares_models_equally_hides_them_and_escapes_paper_text():
    from eval.marking import choose, form
    row = {"question": "Why <b>?", "answer": "Because.", "cited": [2], "passages": ["not shown", "<script>x</script>"]}
    answers = {"model-one": {f"q{n}": row for n in range(9)}, "model-two": {f"q{n}": row for n in range(9)} | {"refused": row | {"answer": "", "cited": []}}}
    items = choose(answers, 10)
    assert sorted(m for m, _ in items) == ["model-one"] * 5 + ["model-two"] * 5 and "refused" not in [q for _, q in items]
    page = form(items, answers)
    assert page.count("<article") == 10 and "model-one" not in page and "not shown" not in page
    assert "<script>x" not in page and "&lt;script&gt;x" in page


def test_a_limit_without_a_stated_time_waits_a_minute_and_a_long_one_stops(monkeypatch):
    from engine.core.models import Busy
    from eval import answers
    slept, replies = [], [Busy("slow down", None), "answered"]

    def reply(models, context):
        r = replies.pop(0)
        if isinstance(r, Exception):
            raise r
        return r
    monkeypatch.setattr(answers.time, "sleep", slept.append)
    monkeypatch.setattr(answers.rag, "answer", reply)
    assert answers._patient(None, None) == "answered" and slept == [61]
    replies[:] = [Busy("come back tomorrow", "3600")]
    with pytest.raises(Busy):
        answers._patient(None, None)


def test_reranker_scores_are_saved_so_a_stopped_run_goes_on(tmp_path):
    from engine.core.models import RERANKER, Cache
    m = ModelClient(cache=tmp_path / "calls.db")
    m.cache.put(Cache.key("in_process", RERANKER.name, "q", ["a", "b"]), {"scores": [0.1, 0.9], "prompt_eval_count": 12}, 2.5)
    assert m.rerank("q", ["a", "b"], DataClass.PUBLIC) == [0.1, 0.9]
    assert m.calls[0].cached and m.calls[0].seconds == 2.5 and m.calls[0].tokens_in == 12


def test_marking_form_draws_formulas_and_tables_and_loses_no_text():
    from eval.marking import readable
    page = readable("Energy <b>\nsystem | fidelity\nA | 99 %\nEnd.")
    assert page == "<p>Energy &lt;b&gt;</p><table><tr><td>system</td><td>fidelity</td></tr><tr><td>A</td><td>99 %</td></tr></table><p>End.</p>"
    pytest.importorskip("latex2mathml")  # Comes with Docling, which CI does not install.
    drawn = readable(r"Of $\mathrm{Ca}_{2}$ and \(a | b\) here")
    assert drawn.count("<math") == 2 and "$" not in drawn and "<table" not in drawn and "here" in drawn


def test_stage3_gate_fails_on_a_reversed_step_and_never_runs_test_twice(tmp_path, monkeypatch):
    from eval import stage3_gate as gate
    dev = {"search": [{"decision": "start", "gain": None}, {"decision": "kept", "gain": {"section@5": {"low": 0.01}}}]}
    answered = {"errors": 0, "answered_but_should_refuse": {"mean": 0.0}, "refused_but_should_answer": {"mean": 0.2}}

    def ok(gain=0.01, control=0.0, answered=answered, dev=dev):
        return all(gate.checks(dev, {"a_over_b": {"section@5": {"mean": gain}}}, {"a": control}, answered).values())
    assert ok()
    assert not ok(gain=0.0) and not ok(gain=-0.01) and not ok(control=0.3) and not ok(answered={**answered, "errors": 1})
    assert not ok(dev={"search": [{"decision": "open", "gain": None}]})
    done = tmp_path / "test.json"
    done.write_text("{}")
    monkeypatch.setattr(gate, "RESULT", done)
    monkeypatch.setattr(gate.ladder, "measure", lambda *a: pytest.fail("the test split was opened again"))
    with pytest.raises(SystemExit):
        gate.main("test")
