"""Do notes on other subjects hurt answers from papers? python -m eval.noise [MODEL [NOTES]]

The 100 dev questions of stage 3, with the same passages, model and seed, and ten (or NOTES, at most 20) invented notes that answer none of them.
"""
import json
import re
import sys
from datetime import UTC, datetime

from engine.core.contracts import Access, DataClass, Memory
from engine.core.models import ModelError
from engine.memory import notes
from engine.rag import answer as rag
from engine.rag.search import search
from engine.service import PLAN
from eval import answers
from eval.corpus import USER, WORK, build
from eval.memory import RESULTS, Models
from eval.runs import gain, load, save

SAID = ["I work at Larkfield Labs.", "My cat is called Pixel.", "The grant deadline is 18 March.", "I am allergic to walnuts.", "My sister Ione lives in Dunmarrow.",
        "I prefer tea to coffee.", "Our group meets on Tuesdays at ten.", "My flight leaves from gate C11.", "I am writing a thesis on search engines.", "My laptop has 16 GB of memory.",
        "I moved to Brackenholt in May.", "My bicycle is at the repair shop.", "I had soup for lunch.", "My landlord is called Tobias.", "I water the plants on Sundays.",
        "My passport expires in 2031.", "I am learning to play the cello.", "My favourite colour is green.", "The dentist moved my visit to Friday.", "I lent my umbrella to Priya."]


def run(model: str = "qwen3:4b", read: int = rag.NOTES) -> dict:
    if read > len(SAID):
        raise ValueError(f"there are only {len(SAID)} invented notes")
    models, now = Models(chat_model=model, cache=WORK / "calls.db"), datetime(2026, 12, 1, tzinfo=UTC)
    store, asked = build(models.embed_model), answers.sample("dev")
    access = Access(owner_id=USER, data_class=DataClass.PUBLIC)
    told = [Memory(memory_id=f"noise-{i}", type="semantic", content=t, sources=[notes.said(t)], learned_at=now, valid_from=now, confidence=1, access=access) for i, t in enumerate(SAID)]
    found = {q: search(store, models, i["query"], USER, DataClass.PUBLIC, PLAN)[-1].hits for q, _, i in asked}
    before, scores = load("answers-" + re.sub(r"\W+", "_", model))["scores"], {}
    for n, (q, kind, info) in enumerate(asked):
        context = rag.assemble(info["query"], USER, found[q][:rag.PASSAGES], told[:read])
        row = {"kind": kind, "paper": info.get("doc") or info["withheld_doc_id"], "passages": len(context.evidence)}
        try:
            got, cited = rag.answer(models, context, now)
        except ModelError as ex:
            if answers.CUT_OFF not in str(ex):
                raise
            scores[q] = row | {"error": str(ex)[:80], "cited_a_note": False}
            continue
        scores[q] = row | {"abstained": got.abstained, "cited_a_note": any(c > len(context.evidence) for c in cited)}
        print(n + 1, kind, got.abstained, before[q].get("abstained"), flush=True)
    paper = {q: r["paper"] for q, r in scores.items()}
    out = {}
    for kind, name in (("withheld", "answered_but_should_refuse"), ("answerable", "refused_but_should_answer")):
        wrong = lambda rows: {q: float(answers.mistake(rows[q])) for q in scores if scores[q]["kind"] == kind}  # noqa: E731, B023
        new, old = wrong(scores), wrong(before)
        out[name] = {"without_notes": sum(old.values()), "with_notes": sum(new.values()), "change": gain(new, old, paper)}
    return {"split": "dev", "model": model, "notes": len(told[:read]), "prompt": rag.NOTES_PROMPT, "summary": out, "cited_a_note": sum(r["cited_a_note"] for r in scores.values()),
            "fewer_passages_read": sum(r["passages"] < rag.PASSAGES for r in scores.values()), "scores": scores}


if __name__ == "__main__":
    result = run(*sys.argv[1:2], *map(int, sys.argv[2:3]))
    print(save("-".join(["noise", *(re.sub(r"\W+", "_", a) for a in sys.argv[1:3])]), result, RESULTS), json.dumps({k: v for k, v in result.items() if k != "scores"}))
