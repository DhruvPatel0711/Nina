"""Does a second, reworded search after a refusal give more good answers without answering what must be refused? On dev only (decision 77).

The questions are asked in the cloud: see eval/cloud.py. Then on this computer, without any model:
python -m eval.second_search judge
"""
import json
import statistics
import sys

from engine.core.contracts import DataClass, Evidence
from engine.core.models import ModelClient, ModelError
from engine.core.store import Store
from engine.rag import answer as rag
from engine.rag.search import Plan, search
from engine.service import PLAN
from eval import corpus
from eval.answers import sample
from eval.cloud import cost, cut_off, results, spread, whole
from eval.corpus import USER, WORK
from eval.runs import gain, save
from eval.second_look import RESULTS

REWORDED = Plan(**{**PLAN.model_dump(), "rewrite": True})
INDEX = "sections-embeddinggemma"
PUBLIC = DataClass.PUBLIC


def pack() -> dict[str, dict]:
    """there: the paper is in the index. left_out: the same question, with its paper taken out of what was found. withheld: its paper was never in it."""
    asked, out = corpus.questions("dev"), {}
    ids = list(asked)
    for n, (q, i) in enumerate(asked.items()):
        other = next(x for x in ids[n + 1:] + ids[:n] if asked[x]["doc"] != i["doc"])
        out[f"there/{q}"] = {"question": i["query"], "other": asked[other]["query"], "without": None}
        out[f"left_out/{q}"] = {"question": i["query"], "other": None, "without": i["doc"]}
    return out | {f"withheld/{q}": {"question": i["query"], "other": None, "without": None} for q, kind, i in sample("dev") if kind == "withheld"}


class Swapped:
    """The same models, but a rewording is made for another question."""
    def __init__(self, models: ModelClient, other: str):
        self.models, self.other = models, other

    def __getattr__(self, name):
        return getattr(self.models, name)

    def chat(self, system, user, *more):
        return self.models.chat(system, self.other, *more)


def place(e: Evidence) -> list:
    return [e.chunk.sources[0].doc_id, e.chunk.sources[0].locator.index]


def tried(models: ModelClient, question: str, hits: list[Evidence]) -> tuple[dict, set[str]]:
    """One answer from the first five of these passages, and which passages were read."""
    context = rag.assemble(question, USER, hits[:rag.PASSAGES])
    ids = {e.chunk.chunk_id for e in context.evidence}
    try:
        got, cited = rag.answer(models, context)
    except ModelError as ex:
        if not cut_off(ex):
            raise
        return {"end": "none"}, ids  # The user sees an error.
    return {"end": "refused" if got.abstained else "answered", "cited": [place(context.evidence[n - 1]) for n in cited]}, ids


def ask(store: Store, models: ModelClient, i: dict) -> dict:
    """The app's own way first. Only after a refusal: a reworded search, and for comparison the next five passages and a wrong rewording."""
    def found(m, plan):
        return [e for e in search(store, m, i["question"], USER, PUBLIC, plan)[-1].hits if place(e)[0] != i["without"]]
    first = found(models, PLAN)
    out, read = tried(models, i["question"], first)
    out = {"first": {**out, **cost(models)}}
    if out["first"]["end"] != "refused":
        return out
    ways = {"second": lambda: found(models, REWORDED)}
    if i["other"]:
        ways |= {"next": lambda: first, "control": lambda: found(Swapped(models, i["other"]), REWORDED)}
    for way, hits in ways.items():
        before = len(models.calls)
        got, _ = tried(models, i["question"], [e for e in hits() if e.chunk.chunk_id not in read])
        calls = models.calls[before:]
        out[way] = {**got, "seconds": round(sum(c.seconds for c in calls), 2), "tokens": [sum(c.tokens_in for c in calls), sum(c.tokens_out for c in calls)]}
    return out


def run(sent: dict, head: dict, clients: list[ModelClient], folder, limit: int | None) -> None:
    if limit:
        sent = {k: sent[k] for kind in ("there", "left_out", "withheld") for k in [k for k in sent if k.startswith(f"{kind}/")][:limit]}
    stores: dict[int, Store] = {}

    def work(models, _, i):
        if id(models) not in stores:  # One for each graphics card: a connection is not shared between threads.
            stores[id(models)] = Store(WORK / INDEX)
        return ask(stores[id(models)], models, i)
    spread(folder / "second.jsonl", head, sent, clients, work)


def ends(row: dict, way: str | None) -> dict:
    """What the user gets. A second try that never ends leaves the refusal as it was."""
    if row["first"]["end"] != "refused" or not way or row[way]["end"] != "answered":
        return row["first"]
    return row[way]


def judge() -> dict:
    sent, rows = results("second")
    whole(rows, sent["second"])
    asked = corpus.questions("dev")
    paper, there = {q: i["doc"] for q, i in asked.items()}, {q: rows[f"there/{q}"] for q in asked}
    ways = {"first": None, "second": "second", "next": "next", "control": "control"}
    shown = {n: {q: ends(r, w)["end"] == "answered" for q, r in there.items()} for n, w in ways.items()}
    good = {n: {q: float(shown[n][q] and [asked[q]["doc"], asked[q]["section"]] in ends(r, w)["cited"]) for q, r in there.items()} for n, w in ways.items()}
    share = {n: round(sum(good[n].values()) / sum(shown[n].values()), 4) for n in ways}
    refused = {kind: {n: {k: float(ends(r, w)["end"] == "refused") for k, r in rows.items() if k.startswith(f"{kind}/")} for n, w in (("first", None), ("second", "second"))} for kind in ("left_out", "withheld")}
    must = {kind: gain(r["second"], r["first"], {k: paper.get(k.split("/")[1], k) for k in r["first"]}) for kind, r in refused.items()}
    gains = {"good_answers": gain(good["second"], good["first"], paper), "over_the_next_passages": gain(good["second"], good["next"], paper),
             "next_passages": gain(good["next"], good["first"], paper), "control_rewording_of_another_question": gain(good["control"], good["next"], paper)}
    if gains["control_rewording_of_another_question"]["keep"]:
        raise SystemExit("the control passed: the rewording of another question must not help")
    checks = {"more good answers": gains["good_answers"]["keep"], "more than the next five passages": gains["over_the_next_passages"]["keep"],
              "not one of the 50 fewer refused": must["withheld"]["mean"] >= 0, "at most 1 point fewer refused without the paper": must["left_out"]["mean"] >= -0.01,
              "share of good answers does not fall": share["second"] >= share["first"]}
    more = [r for r in rows.values() if "second" in r]
    return {"split": "dev", "model": ModelClient().chat_model, "prompt": rag.PROMPT, "checks": checks, "passed": all(checks.values()), "gains": gains, "refused_when_it_must": must,
            "counts": {n: {"good": int(sum(good[n].values())), "shown": sum(shown[n].values()), "share": share[n]} for n in ways} | {k: {n: int(sum(v.values())) for n, v in r.items()} | {"of": len(r["first"])} for k, r in refused.items()},
            "cost": {"second_searches": {kind: sum("second" in r for k, r in rows.items() if k.startswith(f"{kind}/")) for kind in ("there", "left_out", "withheld")},
                     "first_seconds_median": statistics.median(r["first"]["seconds"] for r in rows.values()), "second_seconds_median": statistics.median(r["second"]["seconds"] for r in more),
                     "second_tokens_in_median": statistics.median(r["second"]["tokens"][0] for r in more), "second_tokens_out_median": statistics.median(r["second"]["tokens"][1] for r in more)},
            "scores": {k: {n: r[n]["end"] for n in ("first", "second", "next", "control") if n in r} | ({"good": [int(good[n][k.split("/")[1]]) for n in ways]} if k.startswith("there/") else {}) for k, r in rows.items()}}


if __name__ == "__main__":
    if sys.argv[1:] != ["judge"]:
        sys.exit(__doc__)
    result = judge()
    print(save("second-search", result, RESULTS), json.dumps({k: v for k, v in result.items() if k != "scores"}, indent=1))
