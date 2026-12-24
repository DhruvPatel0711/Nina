"""The scripted changed-fact and conflict cases, through the app's own service with real models: python -m eval.lifecycle [MODEL]

The user's choice of which note a sentence replaces comes from the case, as a person would choose it on the page. What the model
would have suggested is noted beside it. Documents are plain text, not PDFs read by Docling. All cases are synthetic.
"""
import json
import re
import sys
import tempfile

from engine.core.contracts import Block, ParseResult
from engine.core.models import ModelClient
from engine.service import Service
from eval.cases import Case, load_cases
from eval.runs import save

KINDS = ("changed_fact", "conflict")
MARK = b"%PDF-"


def _parse(doc, path) -> ParseResult:
    return ParseResult(doc_id=doc.doc_id, version=doc.version, parser="plain", parser_version="1",
                       blocks=[Block(kind="text", text=path.read_bytes().removeprefix(MARK).decode(), locator={"kind": "page", "page": 1})])


def play(case: Case, nina: Service) -> dict:
    ids, suggested = {}, []
    for s in case.steps:
        if s.op == "ingest":  # The app cannot say yet that one document replaces another, so both stay.
            nina.finish(nina.ingest(MARK + s.text.encode(), f"{s.ref}.pdf", s.user), s.user)
        elif s.op == "say":
            got = nina.check(s.text, s.user)
            suggested.append({"right": (got.memory_id if got.action == "supersede" else None) == ids.get(s.replaces), "action": got.action})
            ids[s.ref] = nina.remember(s.text, s.user, "supersede" if s.replaces else "create", ids.get(s.replaces)).memory_id
        else:
            nina.forget(ids[s.ref], s.user)
    probes = []
    for p in case.probes:
        got = nina.ask(p.question, p.user).answer
        said = " ".join(got.text.lower().split())
        found = [e for e in p.expect if e.lower() in said]
        probes.append({"question": p.question, "answer": got.text, "expected": p.expect, "found": found, "forbidden": [f for f in p.forbid if re.search(rf"\b{re.escape(f.lower())}\b", said)],
                       "abstained": got.abstained})
        probes[-1]["passed"] = got.abstained if not p.expect else len(found) == len(p.expect) and not probes[-1]["forbidden"]
    return {"category": case.category, "passed": all(p["passed"] for p in probes), "probes": probes, "suggestions": suggested,
            "document_replaced": any(s.op == "ingest" and s.replaces for s in case.steps)}


def run(model: str = "qwen3:4b") -> dict:
    out = {}
    for case in load_cases():
        if case.category in KINDS:
            with tempfile.TemporaryDirectory() as root:
                nina = Service(root, ModelClient(chat_model=model), parse=_parse, parser_version="plain")
                try:
                    out[case.case_id] = play(case, nina)
                finally:
                    nina.close()
            print(case.case_id, out[case.case_id]["passed"], [(p["answer"], p["found"], p["forbidden"]) for p in out[case.case_id]["probes"]], out[case.case_id]["suggestions"], flush=True)
    said = [s for r in out.values() for s in r["suggestions"]]
    return {"origin": "synthetic", "model": model, "documents": "plain text, not read by Docling", "passed": sum(r["passed"] for r in out.values()), "cases": len(out),
            "suggestions_right": sum(s["right"] for s in said), "suggestions": len(said), "scores": out}


if __name__ == "__main__":
    from engine import service
    from eval.memory import RESULTS
    service.SUGGEST = True  # Off in the app (decision 45). Here it is only noted beside the user's choice.
    result = run(*sys.argv[1:2])
    print(save("lifecycle" + "".join("-" + re.sub(r"\W+", "_", m) for m in sys.argv[1:2]), result, RESULTS), json.dumps({k: v for k, v in result.items() if k != "scores"}))
