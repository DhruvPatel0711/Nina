"""Answers on dev, with the app's own search and prompt: python -m eval.answers MODEL [MODEL ...]

MODEL is an Ollama name, or groq:NAME or gemini:NAME. 50 questions whose paper was withheld, and one question from each of
50 other papers. Every reply is cached, so a run that hits a limit goes on where it stopped.
"""
import json
import random
import re
import statistics
import sys
import time

from engine.core.contracts import DataClass
from engine.core.models import Busy, CloudModels, ModelClient, ModelError
from engine.rag import answer as rag
from engine.rag.search import search
from engine.service import PLAN
from eval.corpus import GOLD, USER, WORK, build, questions
from eval.runs import SEED, interval, save

EACH = 50


def sample(split: str = "dev") -> list[tuple[str, str, dict]]:
    """(question ID, kind, question), the two kinds by turns, so a run that stops early still holds both."""
    withheld = json.loads((GOLD / f"{split}_source_withheld_queries.json").read_text(encoding="utf-8"))["queries"]
    rng, by_paper = random.Random(SEED), {}
    asked = questions(split)
    for q, info in asked.items():
        by_paper.setdefault(info["doc"], []).append(q)
    order, chosen = rng.sample(sorted(by_paper), min(EACH, len(by_paper))), []
    while len(chosen) < EACH:  # One question from each paper, and more rounds only when there are fewer than 50 papers, as in test.
        for p in order:
            if by_paper[p] and len(chosen) < EACH:
                chosen.append(rng.choice(by_paper[p]))
                by_paper[p].remove(chosen[-1])
    return [x for a, b in zip(sorted(withheld), chosen) for x in ((a, "withheld", withheld[a]), (b, "answerable", asked[b]))]


def client(name: str) -> ModelClient:
    provider, _, model = name.partition(":")
    return CloudModels(provider, model, WORK / "calls.db") if provider in ("groq", "gemini") else ModelClient(chat_model=name, cache=WORK / "calls.db")


def measure(name: str, split: str) -> tuple[dict, dict]:
    """The saved result, and the texts, which must stay out of git."""
    local, models = ModelClient(cache=WORK / "calls.db"), client(name)
    store = build(local.embed_model)
    scores, texts = {}, {}
    asked = sample(split)
    # All searches first. By turns, Ollama loads both models again for every question.
    found = {q: search(store, local, info["query"], USER, DataClass.PUBLIC, PLAN)[-1].hits for q, _, info in asked}
    for q, kind, info in asked:
        hits = found[q]
        context = rag.assemble(info["query"], USER, hits[:rag.PASSAGES])
        places = [(e.chunk.sources[0].doc_id, e.chunk.sources[0].locator.index) for e in context.evidence]
        gold = (info.get("doc"), info.get("section"))
        models.calls.clear()
        try:
            got, cited = _patient(models, context)
        except Busy as ex:
            print(name, "stopped by a limit:", ex)
            break
        except ModelError:
            if not scores:  # The very first call failed: a wrong key or model name, so every other call would fail too.
                raise
            try:  # Once more, because a timeout is not the model's answer. A second failure counts.
                got, cited = _patient(models, context)
            except ModelError as ex:
                scores[q] = {"kind": kind, "error": str(ex)[:80]}
                continue
        call = models.calls[-1]
        scores[q] = {"kind": kind, "paper": info.get("doc") or info["withheld_doc_id"], "abstained": got.abstained, "gold_section_read": gold in places, "gold_paper_read": gold[0] in [p for p, _ in places],
                     "cited_gold_section": any(places[n - 1] == gold for n in cited), "numbers_in_text": bool(re.search(r"\s\[\d+(?:\s*,\s*\d+)*\]|[Pp]assage \d", got.text)),
                     "seconds": round(call.seconds, 2), "tokens_in": call.tokens_in, "tokens_out": call.tokens_out}
        texts[q] = {"question": info["query"], "answer": got.text, "cited": cited, "passages": [e.chunk.text for e in context.evidence]}
        print(name, len(scores), scores[q]["kind"], got.abstained, scores[q]["seconds"], flush=True)
    return {"split": split, "model": name, "plan": PLAN.model_dump(), "prompt": rag.PROMPT, "summary": summary(scores), "scores": scores}, texts


def run(name: str) -> None:
    result, texts = measure(name, "dev")
    file = re.sub(r"\W+", "_", name)
    (WORK / "answers").mkdir(exist_ok=True)
    (WORK / "answers" / f"{file}.json").write_text(json.dumps(texts), encoding="utf-8")  # Ignored by git: it holds benchmark text.
    print(save(f"answers-{file}", result))


def _patient(models: ModelClient, context):
    """Wait for limits that end within two minutes. Without a stated time, wait a minute: most limits count by the minute."""
    for _ in range(5):
        try:
            return rag.answer(models, context)
        except Busy as ex:
            wait = 60 if ex.wait is None else ex.wait
            if wait > 120:
                raise
            time.sleep(wait + 1)
    return rag.answer(models, context)


CUT_OFF = "stopped by: length"


def mistake(r: dict) -> bool:
    """A refusal that should be an answer, or the reverse. A reply that never ended is a mistake of the model too (decision 52)."""
    return CUT_OFF in r["error"] if "error" in r else r["abstained"] == (r["kind"] == "answerable")


def summary(scores: dict[str, dict]) -> dict:
    """Both mistakes. A refusal is split by whether search had found the gold section, or the model would be blamed for the search."""
    good = {q: r for q, r in scores.items() if "error" not in r}

    def rate(rows, wrong):
        return interval([(r.get("paper", q), float(wrong(r))) for q, r in rows.items()]) if rows else None
    withheld = {q: r for q, r in good.items() if r["kind"] == "withheld"}
    normal = {q: r for q, r in good.items() if r["kind"] == "answerable"}
    asked = {q: r for q, r in scores.items() if r["kind"] == "answerable" and (q in good or CUT_OFF in r["error"])}
    return {"errors": len(scores) - len(good),
            "answered_but_should_refuse": rate(withheld, lambda r: not r["abstained"]),
            "refused_but_should_answer": rate(asked, mistake),  # Or never ended, which gives the user no answer either.
            "refused_with_gold_section_read": rate({q: r for q, r in normal.items() if r["gold_section_read"]}, lambda r: r["abstained"]),
            "refused_with_gold_section_missed": rate({q: r for q, r in normal.items() if not r["gold_section_read"]}, lambda r: r["abstained"]),
            "cited_gold_section_when_read": rate({q: r for q, r in normal.items() if r["gold_section_read"] and not r["abstained"]}, lambda r: r["cited_gold_section"]),
            "numbers_in_text": sum(r["numbers_in_text"] for r in good.values()),
            "seconds_median": statistics.median(r["seconds"] for r in good.values()) if good else None,
            "tokens_in_median": statistics.median(r["tokens_in"] for r in good.values()) if good else None}


if __name__ == "__main__":
    for m in sys.argv[1:]:
        run(m)
