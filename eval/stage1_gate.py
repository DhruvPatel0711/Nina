"""Stage 1 gate: real papers through the real command line, Docling and Ollama. Uses dev data only.

Checks: a killed import resumes, a second import adds nothing, every citation in the index points to text that is on
that page, and a few questions get an answer or an abstention. The questions are a smoke test, not a benchmark.
"""
import json
import re
import statistics
import subprocess
import sys
import tempfile
import time
import unicodedata
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from difflib import SequenceMatcher
from pathlib import Path

import pypdfium2 as pdfium

from engine.core.contracts import DataClass, ParseResult, SourceRef
from engine.docs.parse import parser_version
from engine.service import Service

ROOT = Path(__file__).parents[1]
PDFS = ROOT / "data/raw/vectara_open_ragbench/revision_63f6b052ff83/pdfs"
QUESTIONS = ROOT / "data/evaluation_only/rag/vectara"
RESULT = ROOT / "eval/results/stage1_gate.json"
PAPERS = ["2411.16245v2", "2411.05391v4", "2409.12237v2"]  # Two of the shortest dev papers, and one with merged table cells.
SYNTHETIC = ["syn-01-pdf", "syn-03-pdf", "syn-05-pdf2col"]
USER, EACH, FOUND = "local", 4, 0.9


def letters(text: str) -> str:
    """Letters and digits only: the two readers differ on spaces, hyphens and ligatures."""
    return re.sub(r"[\W_]+", "", unicodedata.normalize("NFKC", text)).lower()


def share_on_page(ref: SourceRef, pdf) -> float:
    """How much of the snippet pdfium finds, in order, inside the cited box."""
    page, box = pdf[ref.locator.page - 1], ref.locator.bbox
    height = page.get_height()
    there = letters(page.get_textpage().get_text_bounded(box.left - 2, height - box.bottom - 2, box.right + 2, height - box.top + 2))
    want = letters(ref.snippet)
    if not want or want in there:
        return 1.0
    return sum(m.size for m in SequenceMatcher(None, want, there, autojunk=False).get_matching_blocks()) / len(want)


def check_citations(nina: Service) -> dict:
    shares, kinds, pdfs = defaultdict(list), {}, {}
    for r in nina.store.db.execute("SELECT output FROM stages WHERE stage = 'parse'"):
        p = ParseResult.model_validate_json(r["output"])
        kinds |= {(p.doc_id, b.locator): b.kind for b in p.blocks}
        pdfs[p.doc_id] = pdfium.PdfDocument(nina.store.file_path(p.version))
    refs = {SourceRef.model_validate(s) for r in nina.store.db.execute("SELECT sources FROM chunks") for s in json.loads(r["sources"])}
    refs = sorted(refs, key=lambda r: r.model_dump_json())
    # Control: the same check against another passage's place must fail, or passing it would mean nothing.
    by_doc = [[r for r in refs if r.doc_id == d] for d in pdfs]
    wrong = [share_on_page(a.model_copy(update={"locator": b.locator}), pdfs[a.doc_id])
             for rs in by_doc for a, b in zip(rs, rs[len(rs) // 2:] + rs[:len(rs) // 2])
             if a.locator != b.locator and len(letters(a.snippet)) >= 20]
    no_letters = 0
    for ref in refs:
        no_letters += not letters(ref.snippet)
        shares[kinds[ref.doc_id, ref.locator]].append(share_on_page(ref, pdfs[ref.doc_id]))
    return {"threshold": FOUND, "checked": len(refs), "without_letters_or_digits": no_letters,
            "failed": sum(s < FOUND for v in shares.values() for s in v),
            "control_wrong_place": {"checked": len(wrong), "failed": sum(s < FOUND for s in wrong)},
            "by_kind": {k: {"checked": len(v), "failed": sum(s < FOUND for s in v), "lowest": round(min(v), 2),
                            "median": round(statistics.median(v), 2)} for k, v in sorted(shares.items())}}


def rows(nina: Service) -> dict:
    return {t: nina.store.db.execute(f"SELECT count(*) FROM {t}").fetchone()[0] for t in ("documents", "jobs", "chunks", "vectors")}


def kill_and_resume(storage: Path, pdf: Path) -> dict:
    """Kill the command line right after parsing, then run the same command again."""
    command = [sys.executable, "-m", "engine", "--storage", str(storage), "ingest", str(pdf), "--data-class", "public"]
    nina = Service(storage)
    first = subprocess.Popen(command, cwd=ROOT, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    parsed = "SELECT key, seconds FROM stages WHERE stage = 'parse'"
    while not (before := nina.store.db.execute(parsed).fetchone()):
        if first.poll() is not None:
            raise RuntimeError("the import ended before it was killed")
        time.sleep(0.01)
    first.kill()
    first.wait()
    state = nina.store.db.execute("SELECT state FROM jobs").fetchone()["state"]
    start = time.perf_counter()
    second = subprocess.run(command, cwd=ROOT, capture_output=True, text=True, encoding="utf-8")
    after = nina.store.db.execute(parsed).fetchone()
    out = {"state_after_kill": state, "parse_seconds": round(before["seconds"], 1), "resume_seconds": round(time.perf_counter() - start, 1),
           "parse_reused": tuple(before) == tuple(after), "finished": second.returncode == 0}
    nina.close()
    return out


def ask(nina: Service, questions: list[tuple[str, str]], gold_docs: dict[str, str]) -> list[dict]:
    out = []
    for qid, text in questions:
        start = time.perf_counter()
        r = nina.ask(text, USER)
        found = {nina.store.document(s.doc_id).filename.removesuffix(".pdf") for e in r.evidence for s in e.chunk.sources}
        out.append({"question_id": qid, "abstained": r.answer.abstained, "citations": len(r.answer.citations),
                    "gold_paper_retrieved": gold_docs[qid] in found if qid in gold_docs else None,
                    "seconds": round(time.perf_counter() - start, 1)})
    return out


def load(name: str):
    return json.loads((QUESTIONS / name).read_text(encoding="utf-8"))


def main() -> int:
    # The kill test has its own storage, so it can run beside the other imports. Import times are therefore a little high.
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp, ThreadPoolExecutor(1) as pool:
        killed = pool.submit(kill_and_resume, Path(tmp) / "killed", PDFS / f"{PAPERS[1]}.pdf")
        nina = Service(Path(tmp) / "main")
        files = [PDFS / f"{p}.pdf" for p in PAPERS] + [ROOT / f"data/synthetic/{s}.pdf" for s in SYNTHETIC]
        jobs = [nina.finish(nina.ingest(f.read_bytes(), f.name, USER, DataClass.PUBLIC), USER) for f in files]
        once = rows(nina)
        for f in files:
            nina.finish(nina.ingest(f.read_bytes(), f.name, USER, DataClass.PUBLIC), USER)
        twice = rows(nina)
        resume = killed.result()
        print("resume", resume, flush=True)
        print("rows", once, twice, flush=True)
        citations = check_citations(nina)
        print("citations", json.dumps(citations), flush=True)
        queries, gold = load("dev_queries.json"), {q: v["doc_id"] for q, v in load("dev_qrels.json").items()}
        text = {q: v if isinstance(v, str) else v["query"] for q, v in queries.items()}
        covered = [(q, text[q]) for q in sorted(gold) if gold[q] in PAPERS][:EACH]
        # These papers are not in the index, so the right reply is to abstain.
        withheld = [(q, text[q]) for q in sorted(gold) if gold[q] not in PAPERS][:EACH]
        answers = {"paper_in_index": ask(nina, covered, gold), "paper_not_in_index": ask(nina, withheld, {})}
        print("answers", json.dumps(answers), flush=True)
        out = {"parser": parser_version(), "chat_model": nina.models.chat_model, "embed_model": nina.models.embed_model, "split": "dev",
               "files": [{"file": f.name, "state": j["state"], "stage_seconds": j["finished_stages"]} for f, j in zip(files, jobs)],
               "resume": resume, "rows_after_one_import": once, "rows_after_two_imports": twice, "citations": citations, "answers": answers}
        nina.close()
    ok = {"all_imported": all(j["state"] == "done" for j in jobs), "resumed": resume["parse_reused"] and resume["finished"],
          "no_duplicates": once == twice, "citations_on_page": citations["failed"] == 0,
          "citation_check_can_fail": citations["control_wrong_place"]["failed"] >= FOUND * citations["control_wrong_place"]["checked"] > 0,
          "cited_answer": any(a["citations"] for a in answers["paper_in_index"])}
    RESULT.write_text(json.dumps({"gate": ok, **out}, indent=1) + "\n", encoding="utf-8", newline="\n")
    print("gate", ok)
    return not all(ok.values())


if __name__ == "__main__":
    sys.exit(main())
