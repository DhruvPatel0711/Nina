"""Does selected text belong in the search? Dev questions, each asked as if the user had selected words first: python -m eval.quote

The selections are drawn by code, so results are synthetic. Written before any result:
here: words from the section that answers the question. elsewhere: another section of the same paper. other paper: the control.
A way of searching is kept only if it does not lose the answer when the selection is elsewhere (interval against the question alone
not wholly below zero) and finds the selected passage when the question is only "Explain this."
"""
import json
import random
import re
import sys
import threading
from concurrent.futures import ThreadPoolExecutor

from engine.core.contracts import DataClass
from engine.core.models import ModelClient
from engine.core.store import Store
from engine.rag.search import fuse
from eval.corpus import USER, WORK, questions
from eval.runs import ROOT, SEED, gain, interval, save

MODEL, READ, POOL = "embeddinggemma", 5, 50
RESULTS = ROOT / "eval/results/select"
READY = "Explain this."
INDEX = WORK / "sections-embeddinggemma"


def select(text: str, rng: random.Random, longest: int) -> str:
    """Whole sentences from a random place, as a person selects them."""
    parts = re.split(r"(?<=[.!?])\s+", " ".join(text.split()))
    at = rng.randrange(len(parts))
    out = parts[at]
    for p in parts[at + 1:]:
        if len(out) + len(p) >= longest:
            break
        out += " " + p
    return out[:longest]


def main(limit: int) -> int:
    rng = random.Random(SEED)
    asked = questions("dev")
    asked = {q: asked[q] for q in rng.sample(sorted(asked), min(limit, len(asked)))}
    store = Store(INDEX)
    home: dict[tuple, list] = {}
    for r in store.db.execute("SELECT chunk_id, doc_id, text, sources FROM chunks ORDER BY id"):
        home.setdefault((r["doc_id"], json.loads(r["sources"])[0]["locator"]["index"]), []).append((r["chunk_id"], r["text"]))
    store.close()
    picked, texts = {}, {}
    for n, (q, info) in enumerate(asked.items()):
        gold = (info["doc"], info["section"])
        places = {"here": [gold] if gold in home else [], "elsewhere": [p for p in home if p[0] == gold[0] and p != gold], "other paper": [p for p in home if p[0] != gold[0]]}
        if not all(places.values()):
            continue
        texts[q, "alone"] = info["query"]
        for kind, among in places.items():
            chunk_id, text = rng.choice(home[rng.choice(among)])
            quote = select(text, rng, 1500 if n % 2 else 300)
            picked[q, kind] = chunk_id
            texts[q, kind] = quote
            texts[q, kind, "joined"] = f"{quote}\n{info['query']}"
            texts[q, kind, "ready"] = f"{quote}\n{READY}"
    models = ModelClient(embed_model=MODEL, cache=WORK / "calls.db")
    keys = list(texts)
    vectors = dict(zip(keys, models.embed([texts[k] for k in keys], "search_query", DataClass.PUBLIC), strict=True))
    print(len(keys), "searches", flush=True)
    own = threading.local()

    def look(key):
        if not hasattr(own, "store"):
            own.store = Store(INDEX)
        return [own.store.nearest(vectors[key], MODEL, USER, POOL), own.store.matching(texts[key], MODEL, USER, POOL)]

    with ThreadPoolExecutor(4) as pool:
        lists = dict(zip(keys, pool.map(look, keys), strict=True))

    def first(hits):
        return [e.chunk.chunk_id for e in hits[:READ]]

    asks = sorted({k[0] for k in keys})
    paper = {q: asked[q]["doc"] for q in asks}
    right = {q: {c for c, _ in home[asked[q]["doc"], asked[q]["section"]]} for q in asks}
    alone = {q: first(fuse(lists[q, "alone"])) for q in asks}
    base = {q: float(bool(right[q] & set(alone[q]))) for q in asks}
    out = {"questions": len(asks), "question alone": interval([(paper[q], base[q]) for q in asks]), "answer among the five": {}, "selected passage among the five, " + READY: {}}
    for kind in ("here", "elsewhere", "other paper"):
        ways = {
            "one search with both": {q: first(fuse(lists[q, kind, "joined"])) for q in asks},
            "two searches, joined": {q: first(fuse(lists[q, "alone"] + lists[q, kind])) for q in asks},
            "question alone, selected passage first": {q: [picked[q, kind], *(c for c in alone[q] if c != picked[q, kind])][:READ] for q in asks},
        }
        out["answer among the five"][kind] = {}
        for way, got in ways.items():
            new = {q: float(bool(right[q] & set(got[q]))) for q in asks}
            out["answer among the five"][kind][way] = {"share": interval([(paper[q], new[q]) for q in asks])["mean"], "gain": gain(new, base, paper)}
        found = {q: float(picked[q, kind] in first(fuse(lists[q, kind, "ready"]))) for q in asks}
        out["selected passage among the five, " + READY][kind] = interval([(paper[q], found[q]) for q in asks])
    for kind, ways in out["answer among the five"].items():
        for way, r in ways.items():
            print(f"{kind:12} {way:40} {r['share']:.3f}  {r['gain']['mean']:+.3f} ({r['gain']['low']:+.3f} to {r['gain']['high']:+.3f})")
    print("alone", out["question alone"], "\nready", {k: v["mean"] for k, v in out["selected passage among the five, " + READY].items()})
    print(save("search", out, RESULTS))
    return 0


if __name__ == "__main__":
    sys.exit(main(int(sys.argv[1]) if len(sys.argv) > 1 else 300))
