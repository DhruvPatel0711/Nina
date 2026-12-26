"""Does a line of context before each passage help to find the right one? On dev only (decision 76).

The lines are written in the cloud: see eval/cloud.py. Then on this computer, with Ollama for the vectors:
python -m eval.context judge
"""
import json
import random
import statistics
import sys

from engine.core.contracts import DataClass
from engine.core.models import ModelClient, ModelError
from engine.rag import context
from eval import ladder
from eval.cloud import cut_off, results, spread, whole
from eval.corpus import ROOT, blocks, build, papers
from eval.runs import SEED, load, save
from eval.second_look import RESULTS

PUBLIC = DataClass.PUBLIC


def pack() -> dict:
    """For each paper what its passages share, and the passages in the order of the paper."""
    store, out = build(ladder.GEMMA), {}
    for p in papers():
        paper = json.loads((ROOT / p["corpus_json"]).read_text(encoding="utf-8"))
        rows = store.db.execute("SELECT chunk_id, text, sources FROM chunks WHERE doc_id = ? ORDER BY id", (p["doc_id"],)).fetchall()
        out[p["doc_id"]] = {"title": " ".join(paper["title"].split()), "abstract": " ".join(paper["abstract"].split()),
                            "headings": [b.text for s in paper["sections"] for b in blocks(s) if b.kind == "heading" and b.text != "-"],
                            "passages": [[r["chunk_id"], json.loads(r["sources"])[0]["locator"]["index"], r["text"]] for r in rows]}
    store.close()
    return out


def requests(sent: dict) -> dict[str, str]:
    """Passage to what the model reads about it. The text before it comes from the same section only."""
    out = {}
    for paper in sent.values():
        before, section = "", None
        for chunk_id, place, text in paper["passages"]:
            before = before if place == section else ""
            section = place
            out[chunk_id] = context.shown(paper["title"], paper["abstract"], paper["headings"], before, text)
            before = f"{before}\n{text}"[-context.BEFORE:]
    return out


def run(sent: dict, head: dict, clients: list[ModelClient], folder, limit: int | None) -> None:
    def work(models, _, text):
        try:
            return {"line": context.line(models, text, PUBLIC)}
        except ModelError as ex:
            if not cut_off(ex):
                raise
            return {"line": ""}
    spread(folder / "context.jsonl", head, dict(list(requests(sent).items())[:limit]), clients, work)


def dealt(sent: dict, lines: dict[str, str]) -> dict[str, str]:
    """Control: the same lines, each given to a passage of another paper."""
    ids = [[c for c, _, _ in p["passages"]] for p in sent.values()]
    random.Random(SEED).shuffle(ids)
    flat = [c for paper in ids for c in paper]
    step = max(map(len, ids))  # Moved on by the longest paper, no line can stay in its own.
    return {c: lines[flat[(n + step) % len(flat)]] for n, c in enumerate(flat)}


def judge() -> dict:
    sent, got = results("context")
    whole(got, [c for p in sent["context"].values() for c, _, _ in p["passages"]])
    lines = {c: r["line"] for c, r in got.items()}
    plain, runs, without = load("hybrid-gemma"), {"title": ladder.measure("gemma-title", "dev")}, {}
    for name, given in {"lines": lines, "control": dealt(sent["context"], lines)}.items():
        store = build(ladder.GEMMA, lines=given)
        without[name] = store.db.execute("SELECT count(*) FROM words w JOIN chunks c ON w.rowid = c.id WHERE w.text = c.text").fetchone()[0]
        runs[name] = ladder.measure("hybrid-gemma", "dev", store=store)
    gains = {"lines": ladder.gains(runs["lines"], plain), "lines_over_title": ladder.gains(runs["lines"], runs["title"]),
             "title": ladder.gains(runs["title"], plain), "control_lines_of_other_papers": ladder.gains(runs["control"], plain)}
    keep = {k: g["section@5"]["keep"] for k, g in gains.items()}
    if keep["control_lines_of_other_papers"]:
        raise SystemExit("the control passed: lines of other papers must not help")
    return {"split": "dev", "model": ModelClient().chat_model, "passed": keep["lines"] and keep["lines_over_title"], "gains": gains,
            "summary": {"plain": plain["summary"], **{n: r["summary"] for n, r in runs.items()}},
            "indexed_without_a_line": without["lines"], "empty_lines": sum(not x for x in lines.values()),
            "cost": {"passages": len(got), "seconds": round(sum(r["seconds"] for r in got.values())), "seconds_median": statistics.median(r["seconds"] for r in got.values()),
                     "tokens_in": sum(r["tokens"][0] for r in got.values()), "tokens_out": sum(r["tokens"][1] for r in got.values())},
            "scores": {q: {"plain": r["section"], **{n: x["scores"][q]["section"] for n, x in runs.items()}} for q, r in plain["scores"].items()}}


if __name__ == "__main__":
    if sys.argv[1:] != ["judge"]:
        sys.exit(__doc__)
    result = judge()
    print(save("look-context", result, RESULTS), json.dumps({k: v for k, v in result.items() if k != "scores"}, indent=1))
