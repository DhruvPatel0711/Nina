"""Offline tests for the acquisition script. Fixtures are invented, not benchmark text."""
import io
import json
import urllib.error

import pyarrow as pa
import pyarrow.parquet as pq
import pytest

import acquire_datasets as acq


def lme_row(qid, evidence, extra=("noise_1",)):
    ids = [*evidence, *extra]
    return {"question_id": qid, "question_type": "t", "question": "?", "answer": "a", "question_date": "d",
            "haystack_dates": [f"day{i}" for i in range(len(ids))], "haystack_session_ids": ids,
            "haystack_sessions": [[{"role": "user", "content": i, "has_answer": i in evidence}] for i in ids],
            "answer_session_ids": list(evidence)}


@pytest.fixture
def longmem(tmp_path):
    rows = [lme_row(f"q{i}", [f"answer_{i // 2}"]) for i in range(20)] + [lme_row("q0_abs", ["answer_x"])]
    paths = []
    for name in acq.LONGMEM_FILES:
        p = tmp_path / "data/raw/longmemeval" / name
        acq.write_json(p, rows)
        paths.append(p)
    acq.make_longmem(tmp_path, *paths)
    return tmp_path


def read(root, store, condition, split):
    mid = "agent_inputs/" if store == "selected/memory_subsets" else ""
    return acq.json_rows(root / f"data/{store}/longmemeval/{condition}/{mid}{split}.jsonl")


def test_longmem_inputs_have_dates_but_no_gold(longmem):
    for condition in ("oracle", "s"):
        for split in ("dev", "test"):
            rows = read(longmem, "selected/memory_subsets", condition, split)
            assert rows and not acq.find_gold(rows)
            assert all(s["date"] for r in rows for s in r["sessions"])


def test_longmem_split_is_shared_and_groups_evidence(longmem):
    seen = {}
    for condition in ("oracle", "s"):
        for split in ("dev", "test"):
            for r in read(longmem, "evaluation_only/memory", condition, split):
                g = r["evaluation"]
                for key in (g["question_id"].removesuffix("_abs"), *g["answer_session_ids"]):
                    assert seen.setdefault(key, split) == split


def test_longmem_evidence_points_at_neutral_session(longmem):
    g = read(longmem, "evaluation_only/memory", "s", "dev")[0]["evaluation"]
    assert g["evidence_session_ids"] == ["s0000"] and g["evidence_turns"] == [["s0000", 0]]


def test_agent_memory_labels_are_removed(tmp_path):
    raw = tmp_path / "data/raw/agent_memory_benchmark"
    acq.write_json(raw / "conversation.json", [{"turn": 1, "role": "user", "content": "hi", "hidden_facts": ["x"]}])
    acq.write_json(raw / "questions.json", [{"question_id": "q1", "question": "?", "ground_truth": "x"}])
    acq.make_agent_memory_benchmark(tmp_path)
    out = tmp_path / "data/selected/memory_subsets/agent_memory_benchmark/agent_inputs/conversation.json"
    assert acq.read_json(out) == [{"turn": 1, "role": "user", "content": "hi"}]


def test_memoryagentbench_keeps_longmemeval_test_questions_out_of_dev(tmp_path):
    d = tmp_path / "data/raw/memoryagentbench/revision_unknown"
    d.mkdir(parents=True)
    rows = [{"context": f"c{i}", "metadata": {"question_ids": [f"q{i}"]}} for i in range(12)]
    for comp in acq.COMPETENCIES:
        pq.write_table(pa.Table.from_pylist(rows), d / f"{comp}.parquet")
    reserved = frozenset(f"q{i}" for i in range(6))
    acq.make_memoryagentbench(tmp_path, reserved)
    dev = acq.json_rows(tmp_path / "data/evaluation_only/memory/memoryagentbench/Accurate_Retrieval/dev.jsonl")
    assert dev and not reserved & {q for r in dev for q in r["fields"]["metadata"]["question_ids"]}


def test_omnidoc_puts_every_type_in_both_splits(monkeypatch, tmp_path):
    m = acq.load_manifest(tmp_path)
    names = [f"{t}{i}.jpg" for t in "abcd" for i in range(5)]
    acq.entry_for(m, "omnidocbench").update(source_revision="r" * 12, remote_files_inspected=[{"path": f"images/{n}"} for n in names])
    acq.save_manifest(tmp_path, m)
    acq.write_json(tmp_path / "data/raw/omnidocbench/OmniDocBench.json", [
        {"page_info": {"image_path": n, "page_attribute": {"data_source": n[0]}}} for n in names])
    monkeypatch.setattr(acq, "download_hf_file", lambda *a: {"local_path": a[-1]})
    acq.build_omnidoc(tmp_path, m, 12)
    for split in ("dev", "test"):
        rows = acq.json_rows(tmp_path / f"data/evaluation_only/docs/omnidocbench/{split}.jsonl")
        assert {r["document_type"] for r in rows} == set("abcd")


def test_memoryagentbench_reads_parquet_and_groups_overlap(tmp_path):
    m = acq.load_manifest(tmp_path)
    acq.entry_for(m, "memoryagentbench")["source_revision"] = "r" * 12
    acq.save_manifest(tmp_path, m)
    base = " ".join(str(i) for i in range(2000))
    contexts = [base, base + " longer tail", *(" ".join(str(i * k) for i in range(9000, 11000)) for k in (3, 7, 11))]
    d = tmp_path / "data/raw/memoryagentbench/revision_rrrrrrrrrrrr"
    d.mkdir(parents=True)
    for comp in acq.COMPETENCIES:
        pq.write_table(pa.table({"context": contexts, "answers": [["a"]] * 5}), d / f"{comp}.parquet")
    result = acq.make_memoryagentbench(tmp_path)["competencies"]["Conflict_Resolution"]
    assert result["rows"] == 5 and result["independent_context_groups"] == 4


@pytest.mark.parametrize("value", [
    [{"sessions": [[{"has_answer": True}]]}], {"a": [{"hidden_facts": []}]},
    {"session_id": "answer_1"}, {"source_id": "q_abs"}])
def test_find_gold_looks_at_every_depth(value):
    assert acq.find_gold(value)


def test_find_gold_allows_locomo_image_query():
    assert not acq.find_gold({"conversation": {"session_1": [{"query": "dog photo", "text": "hi", "dia_id": "D1"}]}})


class Response(io.BytesIO):
    def __init__(self, body, length=None):
        super().__init__(body)
        self.headers = {"Content-Length": str(length or len(body))}


def fake_network(monkeypatch, replies):
    clock, starts = [100.0], []
    monkeypatch.setattr(acq.time, "monotonic", lambda: clock[0])
    monkeypatch.setattr(acq.time, "sleep", lambda s: clock.__setitem__(0, clock[0] + s))

    def urlopen(*_, **__):
        starts.append(clock[0])
        reply = replies.pop(0)
        if isinstance(reply, Exception):
            raise reply
        return reply
    monkeypatch.setattr(acq.urllib.request, "urlopen", urlopen)
    return starts


def http_error(code):
    return urllib.error.HTTPError("u", code, "x", {}, None)


def test_pdf_waits_after_failures(monkeypatch, tmp_path):
    starts = fake_network(monkeypatch, [http_error(503), Response(b"%PDF-1", 99), Response(b"%PDF-1")])
    rec = acq.download_pdf("https://arxiv.org/pdf/1", tmp_path / "a.pdf", 3, [0.0])
    assert rec["bytes"] == 6 and starts[1] - starts[0] >= 6 and starts[2] - starts[1] >= 12
    assert not list(tmp_path.glob("*.part"))


@pytest.mark.parametrize("code", [403, 429])
def test_pdf_stops_when_refused(monkeypatch, tmp_path, code):
    starts = fake_network(monkeypatch, [http_error(code)])
    with pytest.raises(acq.HostRefused):
        acq.download_pdf("https://arxiv.org/pdf/1", tmp_path / "a.pdf", 3, [0.0])
    assert len(starts) == 1


def test_pdf_rejects_other_hosts(tmp_path):
    with pytest.raises(ValueError):
        acq.download_pdf("https://example.com/a.pdf", tmp_path / "a.pdf", 0, [0.0])


def vectara(tmp_path):
    m = acq.load_manifest(tmp_path)
    e = acq.entry_for(m, "vectara_open_ragbench")
    e["source_revision"] = "r" * 12
    raw = tmp_path / "data/raw/vectara_open_ragbench/revision_rrrrrrrrrrrr"
    q, r, a, u = {}, {}, {}, {}
    for d in range(30):
        u[f"d{d}"] = f"https://arxiv.org/pdf/d{d}"
        acq.write_json(raw / f"pdf/arxiv/corpus/d{d}.json", {})
        for n in range(4 if d < 20 else 0):
            k = f"d{d}q{n}"
            q[k], r[k], a[k] = {"query": "?"}, {"doc_id": f"d{d}", "section_id": 0}, "a"
    for name, value in zip(acq.VECTARA_META, (q, r, a, u)):
        acq.write_json(raw / "pdf/arxiv" / name, value)
    e["remote_files_inspected"] = [{"path": p.relative_to(raw).as_posix()} for p in raw.rglob("*.json")]
    return m


def test_vectara_keeps_all_questions_and_is_deterministic(tmp_path):
    m = vectara(tmp_path)
    first = acq.build_vectara(tmp_path, m, 10, 5, 3, False, 0, withheld=6)
    c = first["counts"]
    assert (c["selected_questions"], c["dev_documents"], c["test_documents"]) == (40, 8, 2)
    assert not set(first["dev_document_ids"]) & set(first["test_document_ids"])
    d = acq.read_json(tmp_path / "data/selected/vectara_subset/global_distractors_manifest.json")
    assert len(d["documents"]) == 3 and all(x["corpus_json"] for x in d["documents"])
    corpus = set(first["dev_document_ids"]) | set(first["test_document_ids"])
    held = [json.loads((tmp_path / f"data/evaluation_only/rag/vectara/{s}_source_withheld_queries.json").read_text())["queries"] for s in ("dev", "test")]
    docs = [{x["withheld_doc_id"] for x in h.values()} for h in held]
    assert len(docs[0]) == len(docs[1]) == 3 and not docs[0] & docs[1] and not (docs[0] | docs[1]) & corpus
    assert acq.build_vectara(tmp_path, m, 10, 5, 3, False, 0, withheld=6) == first


def test_changed_file_is_versioned_not_overwritten(tmp_path):
    src, target = tmp_path / "src", tmp_path / "raw/f"
    for body in (b"one", b"two"):
        src.write_bytes(body)
        rec = acq.install_immutable(src, target, tmp_path, "f", "r", "u")
    assert target.read_bytes() == b"one" and (tmp_path / rec["local_path"]).read_bytes() == b"two"


def test_github_download_installs_and_is_reused(monkeypatch, tmp_path):
    starts = fake_network(monkeypatch, [Response(b"data")])
    m = acq.load_manifest(tmp_path)
    args = (tmp_path, m, "locomo", "o/n", "r" * 40, "data/f.json")
    rec = acq.download_github_file(*args)
    assert (tmp_path / rec["local_path"]).read_bytes() == b"data" and not list(tmp_path.rglob("*.part"))
    assert acq.download_github_file(*args)["status"] == "reused_verified" and len(starts) == 1
