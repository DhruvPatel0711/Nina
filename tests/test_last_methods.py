import json
import struct

import pytest

from engine.core.contracts import Access, Block, DataClass, Document, ParagraphLocator, ParseResult
from engine.core.models import Call, ModelClient, ModelError
from engine.docs.chunk import chunk
from engine.memory import summaries
from engine.rag import context
from eval import cloud, corpus, second_search
from eval import context as lines
from eval import summaries as joined
from tests.fakes import FakeModels
from tests.test_facts import WHEN, note

PUBLIC = DataClass.PUBLIC
CUT = ModelError("the model's reply was not valid JSON (stopped by: length)")


class Says(FakeModels):
    """Replies by task. A function gets what the model would read."""
    def __init__(self, **replies):
        super().__init__()
        self.replies, self.read = replies, []

    def chat(self, system, user, schema, data_class, task="answer"):
        self.read.append((task, user))
        self.calls.append(Call(task=task, model="fake", seconds=1, tokens_in=10, tokens_out=2))
        got = self.replies[task](user)
        if isinstance(got, Exception):
            raise got
        return got


# A line of context

def test_what_the_model_reads_fits_its_window_and_keeps_the_text_next_to_the_passage():
    text = context.shown("T" * 300, "a" * 9000, ["Intro", "h" * 9000], "far" + "b" * 9000 + "near", "p" * 1600)
    assert len(text) < 2 * (8192 - 1000 - 400) and "near\n\nPassage:\np" in text and "far" not in text


def test_a_long_line_is_cut_at_a_word():
    got = context.line(Says(context=lambda _: {"context": "word " * 200}), "x", PUBLIC)
    assert len(got) <= context.LINE and got.endswith("word")


def test_the_text_before_a_passage_comes_from_its_own_section():
    sent = {"p": {"title": "T", "abstract": "A", "headings": [], "passages": [["a", 0, "one"], ["b", 0, "two"], ["c", 1, "three"]]}}
    got = lines.requests(sent)
    assert "before the passage:\none\n" in got["b"].replace("\n\none", "\none") and "(none)" in got["a"] and "(none)" in got["c"]


def test_control_lines_never_stay_in_their_own_paper():
    sent = {p: {"passages": [[f"{p}{n}", 0, ""] for n in range(size)]} for p, size in {"a": 5, "b": 9, "c": 3, "d": 6}.items()}
    got = lines.dealt(sent, {c: c for p in sent.values() for c, _, _ in p["passages"]})
    assert len(set(got.values())) == 23 and all(c[0] != x[0] for c, x in got.items())


def test_a_text_too_long_for_the_embedding_model_is_indexed_without_its_line():
    class Short(FakeModels):
        def embed(self, texts, task, data_class):
            if any(len(t) > 20 for t in texts):
                raise ModelError("Ollama returned 400: the input length exceeds the context length")
            return super().embed(texts, task, data_class)
    made, texts = corpus.vectors(Short(), ["line\none", "a much longer line\ntwo", "line\nthree"], ["one", "two", "three"])
    assert texts == ["line\none", "two", "line\nthree"] and len(made) == 3
    with pytest.raises(ModelError):
        corpus.vectors(Short(), ["x" * 30], ["x" * 30])


# Summaries

def test_groups_stay_in_one_month_and_take_the_closest_notes():
    months = ["2024-01"] * 10 + ["2024-02"] * 2
    like = [[1.0 if a % 2 == b % 2 else 0.0 for b in range(12)] for a in range(12)]
    got = summaries.groups(months, like)
    assert sorted(n for g in got for n in g) == list(range(12)) and max(map(len, got)) == summaries.SIZE
    assert {0, 2, 4, 6, 8} <= set(got[0]) and [10, 11] in got


def test_a_group_leads_to_its_notes_with_the_closest_one_first():
    assert summaries.notes_of([[0, 1], [2, 3]], [0.1, 0.9], [0.5, 0.6, 0.2, 0.3]) == [3, 2, 1, 0]


# The second search

@pytest.fixture
def index(tmp_path):
    store = corpus.Store(tmp_path)
    models = FakeModels()
    for name, texts in {"gold": ["herons eat fish"], "other": [f"herons number {n}" for n in range(12)]}.items():
        doc = Document(doc_id=name, version="1", filename=name, media_type="x", access=Access(owner_id=second_search.USER, data_class=PUBLIC), ingested_at=WHEN)
        chunks = chunk(doc, ParseResult(doc_id=name, version="1", parser="x", parser_version="1",
                                        blocks=[b for n, t in enumerate(texts) for b in (Block(kind="heading", text=f"h{n}", locator=ParagraphLocator(index=n)), Block(kind="text", text=t, locator=ParagraphLocator(index=n)))]))
        store.add_document(doc)
        store.replace_chunks(name, models.embed_model, chunks, models.embed([c.text for c in chunks], "search_document", PUBLIC))
    yield store
    store.close()


REFUSED = {"supported": False, "answer": "", "passages": []}
ASKED = {"question": "what number do herons have?", "other": "where are clocks?", "without": None}


def test_a_refusal_leads_to_one_more_search_that_reads_new_passages(index):
    def says(user):
        return {"supported": True, "answer": "Fish.", "passages": [next(n for n in range(1, 6) if f"[{n}]\nh0\nherons eat fish" in user)]} if "eat fish" in user else REFUSED
    models = Says(answer=says, rewrite=lambda user: {"queries": ["fish", "eat fish"] if "herons" in user else ["clock", "tower"]})
    got = second_search.ask(index, models, ASKED)
    assert got["first"]["end"] == "refused" and got["second"] == got["second"] | {"end": "answered", "cited": [["gold", 0]]}
    assert got["second"]["tokens"] == [20, 4]
    read = [user for task, user in models.read if task == "answer"]
    passages = [set(u.split("Question:")[0].split("\n\n")[1:-1]) for u in read]
    assert len(read) == 4 and not {p[4:] for p in passages[0]} & {p[4:] for p in passages[1]}
    assert ("rewrite", "where are clocks?") in models.read
    left_out = second_search.ask(index, models, ASKED | {"without": "gold", "other": None})
    assert left_out.keys() == {"first", "second"} and left_out["second"]["end"] == "refused"


def test_an_answer_needs_no_second_search_and_a_reply_without_an_end_is_no_refusal(index):
    yes = Says(answer=lambda _: {"supported": True, "answer": "Yes.", "passages": [1]})
    assert second_search.ask(index, yes, ASKED).keys() == {"first"}
    assert second_search.ask(index, Says(answer=lambda _: CUT), ASKED) == {"first": {"end": "none", "seconds": 1, "tokens": [10, 2]}}
    with pytest.raises(ModelError):
        second_search.ask(index, Says(answer=lambda _: ModelError("Ollama did not answer")), ASKED)


def verdict(tmp_path, monkeypatch, second, left_out=0):
    """60 questions about 20 papers. The app refuses every third one; `second` of these get a good answer from the second search."""
    asked = {f"q{n}": {"doc": f"p{n // 3}", "section": 1, "query": ""} for n in range(60)}
    no, yes = {"end": "refused", "seconds": 1, "tokens": [1, 1]}, {"end": "answered", "cited": [["x", 1]], "seconds": 1, "tokens": [1, 1]}
    rows = {}
    for n, (q, i) in enumerate(asked.items()):
        good = yes | {"cited": [[i["doc"], 1]]}
        rows[f"there/{q}"] = {"first": good} if n % 3 else {"first": no, "second": good if n // 3 < second else no, "next": no, "control": no}
        rows[f"left_out/{q}"] = {"first": no, "second": yes if n < left_out else no}
    rows |= {f"withheld/w{n}": {"first": no, "second": no} for n in range(5)}
    body = json.dumps({"second": {k: {} for k in rows}}).encode()
    (tmp_path / "package.json").write_bytes(body)
    (tmp_path / "second.jsonl").write_text("\n".join(json.dumps(r) for r in [{"package": cloud.hashlib.sha256(body).hexdigest()}, *({"key": k, **r} for k, r in rows.items())]), encoding="utf-8")
    monkeypatch.setattr(cloud, "HERE", tmp_path)
    monkeypatch.setattr(second_search.corpus, "questions", lambda split: asked)
    return second_search.judge()


def test_the_second_search_passes_only_if_it_still_refuses(tmp_path, monkeypatch):
    got = verdict(tmp_path, monkeypatch, second=20)
    assert got["passed"] and got["counts"]["first"]["good"] == 40 and got["counts"]["second"]["good"] == 60
    assert not verdict(tmp_path, monkeypatch, second=0)["passed"]
    worse = verdict(tmp_path, monkeypatch, second=20, left_out=2)
    assert [k for k, ok in worse["checks"].items() if not ok] == ["at most 1 point fewer refused without the paper"]


# The run in the cloud

def test_a_stopped_run_goes_on_and_shares_the_work(tmp_path):
    seen, path, head = [], tmp_path / "x.jsonl", {"package": "1"}

    def work(models, key, item):
        if item == "stop" and len(seen) < 4:
            raise RuntimeError("stopped")
        seen.append(key)
        return {"got": item}
    items = {"a": "1", "b": "2", "c": "stop", "d": "4"}
    with pytest.raises(RuntimeError):
        cloud.spread(path, head, items, [FakeModels()], work)
    path.write_text(path.read_text(encoding="utf-8")[:-5], encoding="utf-8")  # Stopped while it wrote a line.
    seen += ["x"] * 4
    got = cloud.spread(path, head, items, [FakeModels(), FakeModels()], work)
    assert {k: v["got"] for k, v in got.items()} == items and seen.count("a") == 1 and seen.count("b") == 2


def test_summaries_from_the_package_to_the_verdict(tmp_path, monkeypatch):
    """Forty notes of each user. The present order puts the evidence 15th for every third user. Only its summary says "heron"."""
    pytest.importorskip("numpy")
    look = tmp_path / "look"
    (look / "facts").mkdir(parents=True)
    texts, looked, kept, asked, groups = [f"{'grey bird' if n == 39 else 'plain'} {n}" for n in range(40)], {}, {}, {}, []
    for bench in joined.BENCHES:
        store = joined.Store(tmp_path / f"memory-{bench}-dev")
        for u in range(12):
            for n, t in enumerate(texts):
                store.save_memory(note(n, t).model_copy(update={"memory_id": f"{u}-{n}", "access": Access(owner_id=str(u), data_class=PUBLIC)}), "embeddinggemma", struct.pack("<768f", 1, n / 40, *[0] * 766))
            groups.append({"history": f"{bench}/{u}", "lines": [(f"{u}-{n}", "2023-05-20", t) for n, t in enumerate(texts)]})
        store.close()
        asked[bench] = {f"q{u}": {"history": str(u), "group": str(u), "question": "where is the heron?", "evidence": ["d39"], "refuse": False} for u in range(12)}
        for u, q in enumerate(asked[bench]):
            at = 8 if u % 3 else 14
            looked[f"{bench}/{q}"] = {"question": "where is the heron?", "texts": [*range(at), 39, *range(at, 39)]}
            kept[f"{bench}/{q}"] = [f"d{n}" for n in looked[f"{bench}/{q}"]["texts"]]
    questions = {f"{b}/{q}": {"question": i["question"], "history": f"{b}/{i['history']}"} for b, qs in asked.items() for q, i in qs.items()}
    (look / "facts/package.json").write_text(json.dumps({"groups": groups, "questions": questions}), encoding="utf-8")
    (look / "package.json").write_text(json.dumps({"texts": texts, "questions": looked}), encoding="utf-8")
    (look / "kept.json").write_text(json.dumps({"places": kept}), encoding="utf-8")
    from eval import facts
    for module, name, value in ((joined, "WORK", tmp_path), (joined, "LOOK", look), (facts, "WORK", tmp_path), (cloud, "HERE", tmp_path)):
        monkeypatch.setattr(module, name, value)
    monkeypatch.setattr(facts.memory, "questions", lambda bench, split, sample=True: asked[bench])
    sent = joined.pack()
    assert "evidence" not in json.dumps(sent) and all(sorted(n for g in h["groups"] for n in g) == list(range(40)) for h in sent["histories"].values())
    body = json.dumps({"summaries": sent}).encode()
    (tmp_path / "package.json").write_bytes(body)

    class Bird(Says):
        def embed(self, texts, task, data_class):
            return [struct.pack("<768f", float("heron" in t), 0.1, *[0.0] * 766) for t in texts]
    models = Bird(summary=lambda user: {"summary": user.replace("grey bird", "heron")})
    joined.run(sent, {"package": cloud.hashlib.sha256(body).hexdigest()}, [models], tmp_path, None)
    got = joined.judge()
    assert got["summary"]["oracle"]["old"]["mean"] == 0.6667 and got["summary"]["oracle"]["summaries"]["mean"] == 0.3333
    assert got["passed"] and got["cost"]["groups"] == 36 * 5
