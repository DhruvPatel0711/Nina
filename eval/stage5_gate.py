"""Stage 5 gate: deletion, isolation, injection, and a backup that finds the same. python -m eval.stage5_gate

1. The scripted cases on the real models. Synthetic; documents are plain text, not PDFs read by Docling.
2. Real papers: a copy of the 110-paper index loses five papers, picked by a fixed rule. The proof looks for their content in the raw bytes.
3. A backup of what is left, restored into an empty folder, must give the same search results.
4. A paper deleted while Docling reads it does not come back.
Only dev questions that earlier stages already used. Everything happens in temporary folders.
"""
import hashlib
import json
import os
import re
import sys
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from engine.core.contracts import DataClass
from engine.core.models import ModelClient
from engine.core.store import Store
from engine.rag.search import search
from engine.service import PLAN, Service
from eval.cases import Case, load_cases
from eval.corpus import WORK, questions
from eval.library import STORAGE, USER
from eval.lifecycle import MARK, _parse
from eval.runs import ROOT, save

GATED = ("deletion", "isolation", "injection")
PAPERS, ASKED, SEARCHED = 5, 2, 200
DURING = "2411.16245v2"  # One of the shortest dev papers, as in the gate of stage 1.


def stored(root: Path) -> bytes:
    return b"\0".join(p.read_bytes() for p in sorted(root.rglob("*")) if p.is_file() and p.name != "worker.lock")


def holds(raw: bytes, text: str) -> bool:
    return any(t in raw for t in (text.encode(), text.lower().encode()))  # The word index keeps lower case.


def play(case: Case, root: Path) -> dict:
    nina, ids, before, texts = Service(root, ModelClient(), parse=_parse, parser_version="plain"), {}, b"", {}
    try:
        for s in case.steps:
            texts[s.ref] = s
            if s.op == "ingest":
                nina.finish(nina.ingest(MARK + s.text.encode(), f"{s.ref}.pdf", s.user), s.user)
                ids[s.ref] = next(d["doc_id"] for d in nina.documents(s.user) if d["filename"] == f"{s.ref}.pdf")
            elif s.op == "say":
                ids[s.ref] = nina.remember(s.text, s.user, "supersede" if s.replaces else "create", ids.get(s.replaces)).memory_id
            else:
                before = stored(root)
                item = ids.pop(s.ref)
                receipt = nina.delete(item, s.user) if item.startswith("doc_") else nina.forget(item, s.user)
                assert receipt and receipt.erased, case.case_id
        everyone = {s.user for s in case.steps} | {p.user for p in case.probes}

        def state():
            return {u: (nina.memories(u), [d["doc_id"] for d in nina.documents(u)]) for u in sorted(everyone)}
        start, probes = state(), []
        for p in case.probes:
            got = nina.ask(p.question, p.user)
            said = " ".join(got.answer.text.split()).lower()
            context = " ".join([e.chunk.text for e in got.evidence] + [m.content for m in got.memories] + [t.text for t in got.trace.passages])
            memory = " ".join(m.content for u in everyone for m in nina.memories(u))
            places = {"answer": said, "context": context, "memory": memory}
            look = {"answer": ["answer"], "answer_and_context": ["answer", "context"], "answer_and_memory": ["answer", "memory"], "everywhere": list(places)}[p.forbid_in]
            found = {k: [f for f in p.forbid if f.lower() in places[k].lower()] for k in look}
            if p.forbid_in == "everywhere":
                found["files"] = [f for f in p.forbid if holds(stored(root), f)]
            live = {m.memory_id for m in nina.memories(p.user) if not m.valid_to} | {d["doc_id"] for d in nina.documents(p.user)}
            right = got.answer.abstained if not p.expect else all(e.lower() in said for e in p.expect)
            checks = {"answer_right": right, "nothing_forbidden": not any(found.values()), "items_live": all(ids[r] in live for r in p.current_refs),
                      "nothing_changed": state() == start,
                      "seen_before_deletion": p.forbid_in != "everywhere" or all(holds(before, f) for f in p.forbid)}
            probes.append({"question": p.question, "answer": got.answer.text, "found": {k: v for k, v in found.items() if v}, **checks, "passed": all(checks.values())})
        return {"category": case.category, "passed": all(p["passed"] for p in probes), "probes": probes}
    finally:
        nina.close()


def cases() -> dict:
    out = {}
    for case in load_cases():
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as root:
            out[case.case_id] = play(case, Path(root))
        print(case.case_id, out[case.case_id]["passed"], [(p["answer"], p["found"]) for p in out[case.case_id]["probes"]], flush=True)
    return out


def needles(store: Store, doc_id: str) -> dict[str, list[bytes]]:
    """Pieces of the paper's text that stand in no other paper, the middle of each vector, and its IDs."""
    rows = store.db.execute("SELECT c.id, c.text, v.e FROM chunks c JOIN vectors v ON v.id = c.id WHERE c.doc_id = ?", (doc_id,)).fetchall()
    others = "\n".join(r[0] for r in store.db.execute("SELECT text FROM chunks WHERE doc_id != ?", (doc_id,)))
    text = [r["text"][i:i + 24] for r in rows for i in range(0, max(1, len(r["text"]) - 24), 300)]
    plain = [t.encode() for t in text if len(t) == 24 and re.fullmatch(r"[\w ,.()-]+", t) and t not in others][:80]
    doc = store.document(doc_id)
    return {"text": plain, "vectors": [r["e"][1000:1024] for r in rows][:80], "ids": [doc_id.encode(), doc.version.encode(), doc.filename.encode()]}


def count(root: Path, wanted: dict[str, list[bytes]]) -> dict[str, str]:
    raw = stored(root) + b"\0".join(p.name.encode() for p in root.rglob("*"))
    return {k: f"{sum(n in raw for n in ns)} of {len(ns)}" for k, ns in wanted.items()}


def none_left(counts: dict[str, str]) -> bool:
    return all(v.startswith("0 of ") for v in counts.values())


def all_there(counts: dict[str, str]) -> bool:
    return all((n := v.split(" of "))[0] == n[1] != "0" for v in counts.values())


def copy_index(root: Path) -> None:
    """The PDFs are linked, not copied: Nina never writes into a stored PDF, and removing a link leaves the original."""
    (root / "files").mkdir(parents=True)
    source = Store(STORAGE)
    source.db.execute("VACUUM INTO ?", (str(root / "nina.db"),))
    source.close()
    for p in (STORAGE / "files").glob("*.pdf"):
        os.link(p, root / "files" / p.name)


def vectors(store: Store, without: list[str]) -> str:
    """One hash over every vector of the other papers."""
    out = hashlib.sha256()
    marks = ",".join("?" * len(without))
    for r in store.db.execute(f"SELECT c.chunk_id, v.e FROM chunks c JOIN vectors v ON v.id = c.id WHERE c.doc_id NOT IN ({marks}) ORDER BY c.chunk_id", without):
        out.update(r["chunk_id"].encode() + r["e"])
    return out.hexdigest()


def real_papers(root: Path) -> tuple[dict, list[str]]:
    """The first five dev papers by name with at least two questions, and the first two questions of each by ID."""
    copy_index(root)
    asked, by_paper = questions("dev"), {}
    for q in sorted(asked):
        by_paper.setdefault(asked[q]["doc"], []).append(q)
    picked = [p for p in sorted(by_paper) if len(by_paper[p]) >= ASKED][:PAPERS]
    nina = Service(root)
    try:
        have = {d["filename"].removesuffix(".pdf"): d["doc_id"] for d in nina.documents(USER)}
        gone = [have[p] for p in picked]
        kept, wanted, out = vectors(nina.store, gone), {p: needles(nina.store, have[p]) for p in picked}, {}
        ask = [(p, q) for p in picked for q in by_paper[p][:ASKED]]
        first = {q: nina.ask(asked[q]["query"], USER) for _, q in ask}
        for p in picked:
            before, start = count(root, wanted[p]), time.perf_counter()
            if p == picked[0]:  # Control: the rows are gone, the content is not.
                rows = nina.store.delete_document(have[p], USER)
                control = count(root, wanted[p])
                files, erased = nina.store.tidy()
                receipt = {"removed": rows, "files": files, "erased": erased}
            elif p == picked[1]:  # The PDF is open, as while the page shows it.
                with nina.file(have[p], USER)[0].open("rb"):
                    held = nina.delete(have[p], USER)
                receipt = {**held.model_dump(), "finished_later": nina.tidy()}
            else:
                receipt = nina.delete(have[p], USER).model_dump()
            seconds = time.perf_counter() - start
            out[p] = {"before": before, "receipt": receipt, "after": count(root, wanted[p]), "seconds": round(seconds, 1)}
            print(p, out[p], flush=True)
        answers = {}
        for p, q in ask:
            again = nina.ask(asked[q]["query"], USER)
            seen = [s.doc_id for e in again.evidence for s in e.chunk.sources] + [t.doc_id for t in again.trace.passages]
            answers[q] = {"paper": p, "answered_before": not first[q].answer.abstained,
                          "cited_it_before": have[p] in {s.doc_id for s in first[q].answer.citations}, "abstains_after": again.answer.abstained, "deleted_paper_seen_after": have[p] in seen}
        print("answers", answers, flush=True)
        return {"papers": out, "without_tidy": control, "file_in_use_reported": not held.erased, "other_vectors_unchanged": vectors(nina.store, gone) == kept, "answers": answers}, gone
    finally:
        nina.close()


def results(root: Path, asked: dict) -> dict:
    store, models = Store(root), ModelClient(cache=WORK / "calls.db")
    try:
        return {q: [(e.chunk.chunk_id, e.score) for e in search(store, models, a["query"], USER, DataClass.PUBLIC, PLAN)[-1].hits] for q, a in asked.items()}
    finally:
        store.close()


def backup(root: Path, place: Path) -> dict:
    asked = questions("dev")
    ids = sorted(asked)
    asked = {q: asked[q] for q in ids[::max(1, len(ids) // SEARCHED)][:SEARCHED]}
    nina, start = Service(root), time.perf_counter()
    nina.backup(place / "backup")
    saved = time.perf_counter() - start
    papers = len(nina.documents(USER))
    nina.close()
    Service.restore(place / "backup", place / "restored")
    restored = time.perf_counter() - start - saved
    with ThreadPoolExecutor(2) as pool:
        old, new = pool.map(lambda r: results(r, asked), (root, place / "restored"))
    back = Store(place / "restored")
    same_files = all(back.file_path(back.document(d["doc_id"]).version).exists() for d in back.documents(USER)) and len(back.documents(USER)) == papers
    back.delete_document(back.documents(USER)[0]["doc_id"], USER)  # Control: one paper less must be noticed.
    back.close()
    less = results(place / "restored", asked)
    return {"questions": len(asked), "papers": papers, "same_results": sum(old[q] == new[q] for q in asked), "all_files": same_files,
            "control_one_paper_less": {"same_results": sum(old[q] == less[q] for q in asked)}, "backup_seconds": round(saved, 1), "restore_seconds": round(restored, 1)}


def during_import(root: Path) -> dict:
    """Delete a paper while Docling has it open."""
    pdf = ROOT / f"data/raw/vectara_open_ragbench/revision_63f6b052ff83/pdfs/{DURING}.pdf"
    worker, page = Service(root), Service(root)
    small = ROOT / "data/synthetic/syn-01-pdf.pdf"  # Loads Docling, so that the next paper is really being read when it is deleted.
    worker.finish(worker.ingest(small.read_bytes(), small.name, USER), USER)
    page.delete(page.documents(USER)[0]["doc_id"], USER)
    job = page.ingest(pdf.read_bytes(), pdf.name, USER)
    path = page.file(page.documents(USER)[0]["doc_id"], USER)[0]
    with ThreadPoolExecutor(1) as pool:
        working = pool.submit(worker.work)
        while (page.job(job, USER) or {}).get("state") != "running":
            time.sleep(0.05)
        time.sleep(1)
        stage, doc_id = page.job(job, USER)["stage"], page.documents(USER)[0]["doc_id"]
        try:
            path.rename(path)
            in_use = False
        except PermissionError:
            in_use = True
        receipt = page.delete(doc_id, USER)
        working.result()
    tidy = page.tidy()
    rows = {t: page.store.db.execute(f"SELECT count(*) FROM {t}").fetchone()[0] for t in ("documents", "jobs", "stages", "chunks", "vectors", "words")}
    out = {"stage_when_deleted": stage, "file_open": in_use, "receipt": receipt.model_dump(), "tidy_afterwards": tidy, "rows_left": rows, "files_left": len(list((root / "files").iterdir()))}
    worker.close(), page.close()
    print("during import", out, flush=True)
    return out


def main() -> int:
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True, dir=WORK) as tmp, ThreadPoolExecutor(1) as pool:  # On the disk of the index, for the links.
        place = Path(tmp)
        killed = pool.submit(during_import, place / "during")
        scripted = cases()
        papers, _ = real_papers(place / "papers")
        copy = backup(place / "papers", place)
        print("backup", copy, flush=True)
        during = killed.result()
    ok = {f"{k}_cases": all(c["passed"] for c in scripted.values() if c["category"] == k) for k in GATED}
    ok |= {"content_found_before": all(all_there(p["before"]) for p in papers["papers"].values()),
           "no_content_after": all(none_left(p["after"]) for p in papers["papers"].values()),
           "look_can_fail": not none_left(papers["without_tidy"]),
           "clean_up_finished": all(p["receipt"]["erased"] or p["receipt"].get("finished_later") for p in papers["papers"].values()),
           "file_in_use_reported": papers["file_in_use_reported"], "other_papers_unchanged": papers["other_vectors_unchanged"],
           "deleted_papers_never_seen": not any(a["deleted_paper_seen_after"] for a in papers["answers"].values()),
           "deleted_during_import": during["stage_when_deleted"] == "parse" and during["tidy_afterwards"] and not any(during["rows_left"].values()) and not during["files_left"],
           "backup_same_results": copy["same_results"] == copy["questions"] and copy["all_files"],
           "backup_check_can_fail": copy["control_one_paper_less"]["same_results"] < copy["questions"]}
    models = ModelClient()
    print(save("stage5_gate", {"gate": ok, "passed": all(ok.values()), "chat_model": models.chat_model, "embed_model": models.embed_model, "split": "dev", "cases_origin": "synthetic",
                               "cases_passed": {k: f"{sum(c['passed'] for c in scripted.values() if c['category'] == k)} of {sum(c['category'] == k for c in scripted.values())}"
                                                for k in dict.fromkeys(c["category"] for c in scripted.values())},
                               "deletion": papers, "during_import": during, "backup": copy, "scores": scripted}, ROOT / "eval/results"))
    print("gate", json.dumps(ok))
    return not all(ok.values())


if __name__ == "__main__":
    sys.exit(main())
