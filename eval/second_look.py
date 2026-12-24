"""Can a second, closer look put the right passages and notes first? On dev only (decision 64).

python scripts/build_kaggle.py look       on this computer: questions and what the search found for them, without the gold answers
python -m eval.second_look score METHOD   on a cloud GPU: METHOD is rerank (Kaggle) or match (Colab)
python -m eval.second_look judge METHOD   on this computer, after unpacking the scores into data/eval/look

The first search is the app's own. Its saved question vectors are used, so nothing here runs a model on this computer.
"""
import hashlib
import json
import random
import re
import statistics
import sys
import time
from concurrent.futures import ProcessPoolExecutor

from engine.core.contracts import DataClass
from engine.core.models import MATCHER, RERANKER, Cache, ModelClient
from engine.memory import notes
from engine.rag.search import Plan, search
from eval.library import ROOT, USER
from eval.memory import WORK, Models
from eval.runs import SEED, gain, interval, save

RESULTS = ROOT / "eval/results/stage5b"
LOOK = WORK / "look"  # Ignored by git: it holds benchmark text.
PUBLIC = DataClass.PUBLIC
PASSAGES, NOTES = Plan().rerank_pool, notes.POOL
PARTS = ("papers", "locomo", "oracle", "s")  # The order of the work in the cloud.
READ = {"papers": 5, "notes": 10}
# Its card gives these scores for "What is the capital of China?".
CARD = {"Beijing is the capital of China.": 0.99, "Shanghai is a major financial center.": 0.0041, "北京是中国的首都。": 0.91}
PAIRS = {"What do herons eat?": "Herons feed mostly on small fish and frogs.", "How is granite formed?": "Granite forms when magma cools slowly below the surface.",
         "Who repairs the clock tower?": "A clockmaker from the village mends the tower clock each spring.", "When does the ferry leave?": "The boat to the island departs at nine every morning."}


class Saved(Models):
    """Reads saved question vectors and never starts a model. Ollama must be running, because it names the version of the model."""
    def _post(self, path, data_class, body, *more):
        if not self.cache.get(Cache.key(self.provider, self._digest(body["model"]), path, body)):
            raise SystemExit("a question vector is not saved, so a model would have to run here")
        return super()._post(path, data_class, body, *more)


def searched(part: str) -> list[tuple[str, str, list[str], list]]:
    """For each question of one benchmark: its name, its words, the texts the search found and where these come from."""
    from eval import corpus, memory
    from eval.answer_model import chosen, unseen
    models, out = Saved(cache=WORK / "calls.db"), []
    if part == "papers":
        store = corpus.build(models.embed_model)
        for q, i in corpus.questions("dev").items():
            hits = search(store, models, i["query"], USER, PUBLIC, Plan(words=True))[-1].hits
            out.append((f"papers/{q}", i["query"], [e.chunk.text for e in hits[:PASSAGES]], [[e.chunk.sources[0].doc_id, e.chunk.sources[0].locator.index] for e in hits]))
    else:
        answered = {k.split("/", 1)[1] for k in [*chosen(), *unseen()]}  # Also those to refuse: the answer model reads them if a method finds more.
        store, _ = memory.build(part, "dev", models, part == "s")
        for q, i in memory.questions(part, "dev", part == "s").items():
            if (i["evidence"] and not i["refuse"]) or f"{part}/{q}" in answered:
                hits = notes.search(store, models, i["question"], i["history"], PUBLIC, k=NOTES)
                out.append((f"{part}/{q}", i["question"], [m.content for m in hits], [m.sources[0].doc_id for m in hits]))
    store.close()
    return out


def pools() -> tuple[dict, dict]:
    """What goes to the cloud: questions, texts and which texts to look at. And what stays here: where each text comes from."""
    number, sent, kept = {}, {}, {}
    with ProcessPoolExecutor(len(PARTS)) as pool:
        for q, question, texts, places in (row for part in pool.map(searched, PARTS) for row in part):
            sent[q] = {"question": question, "texts": [number.setdefault(t, len(number)) for t in texts]}
            kept[q] = places
    return {"texts": list(number), "questions": sent}, kept


def pack() -> bytes:
    """Searched once, because it takes minutes. Delete the folder to search again."""
    if (LOOK / "package.json").exists() and (LOOK / "kept.json").exists():
        return (LOOK / "package.json").read_bytes()
    sent, kept = pools()
    body = json.dumps(sent, ensure_ascii=False).encode()
    LOOK.mkdir(parents=True, exist_ok=True)
    (LOOK / "kept.json").write_text(json.dumps({"package": hashlib.sha256(body).hexdigest(), "places": kept}), encoding="utf-8")
    (LOOK / "package.json").write_bytes(body)
    return body


class Known(ModelClient):
    """Word vectors of the texts are made once, as an index would keep them."""
    def __init__(self):
        super().__init__()
        self.known: dict[str, object] = {}

    def word_vectors(self, texts, query, data_class):
        if not query and all(t in self.known for t in texts):
            return [self.known[t].astype("float32") for t in texts]
        return super().word_vectors(texts, query, data_class)

    def learn(self, texts: list[str]) -> None:
        texts, start, done, total = sorted(texts, key=len), time.time(), 0, sum(map(len, texts))
        for n in range(0, len(texts), 16):
            batch = texts[n:n + 16]
            self.known |= zip(batch, (v.astype("float16") for v in super().word_vectors(batch, False, PUBLIC)))
            done += sum(map(len, batch))
            if n % 1600 == 0:
                spent = time.time() - start
                print(f"word vectors: {n + len(batch)} of {len(texts)} texts, about {spent * (total - done) / done / 60:.0f} more minutes", flush=True)


def ready(models: ModelClient, method: str) -> dict:
    """Is the model set up as its makers meant it? Stops the run if not."""
    if method == "rerank":
        got = dict(zip(CARD, models.rerank("What is the capital of China?", list(CARD), PUBLIC)))
        if any(abs(got[t] - want) > 0.05 for t, want in CARD.items()):
            raise SystemExit(f"the scores are not those of the model card: {got}")
        return {"card_examples": [round(v, 4) for v in got.values()]}
    texts = list(PAIRS.values())
    if any(max(zip(models.match(q, texts, PUBLIC), texts))[1] != t for q, t in PAIRS.items()):
        raise SystemExit("the word matching model does not find the text that belongs to a question")
    return {"invented_pairs_found": len(PAIRS)}


def score(method: str) -> None:
    """One line for each question, so a run that stops can go on."""
    body = (LOOK / "package.json").read_bytes()
    sent, out = json.loads(body), LOOK / f"{method}.jsonl"
    models = Known() if method == "match" else ModelClient()
    head = {"package": hashlib.sha256(body).hexdigest(), "method": method, "model": models._digest(RERANKER)[:12] if method == "rerank" else MATCHER.name, **ready(models, method)}
    print("ready:", head, flush=True)
    done = {json.loads(line)["q"] for line in out.read_text(encoding="utf-8").splitlines()[1:]} if out.exists() else set()
    if not out.exists():
        out.write_text(json.dumps(head) + "\n", encoding="utf-8")
    left = {q: i for q, i in sent["questions"].items() if q not in done}
    if method == "match":
        models.learn([sent["texts"][n] for n in sorted({n for i in left.values() for n in i["texts"]})])
    start = time.time()
    with out.open("a", encoding="utf-8") as f:
        for n, (q, i) in enumerate(left.items(), 1):
            models.calls.clear()
            began = time.perf_counter()
            scores = getattr(models, method)(i["question"], [sent["texts"][t] for t in i["texts"]], PUBLIC)
            f.write(json.dumps({"q": q, "scores": [round(s, 6) for s in scores], "seconds": round(time.perf_counter() - began, 3), "tokens": sum(c.tokens_in for c in models.calls)}) + "\n")
            f.flush()
            if n % 50 == 0:
                print(f"{method}: {n} of {len(left)} questions, about {(time.time() - start) / n * (len(left) - n) / 60:.0f} more minutes", flush=True)


def order(places: list, scores: list[float]) -> list:
    """Best first. Equal scores keep the order of the first search."""
    return [p for _, p in sorted(zip(scores, places), key=lambda x: -x[0])]


def found(q: str, places: list, gold: dict) -> dict[str, float]:
    if q.startswith("papers/"):
        first = places.index([gold["doc"], gold["section"]]) + 1 if [gold["doc"], gold["section"]] in places else None
        return {"read": float(bool(first) and first <= READ["papers"]), "first": float(first == 1), "mrr": 1 / first if first else 0.0}
    return {"read": float(set(gold["evidence"]) <= set(places[:READ["notes"]])), "all@5": float(set(gold["evidence"]) <= set(places[:5]))}


def judge(method: str) -> dict:
    from eval import corpus, memory
    kept = json.loads((LOOK / "kept.json").read_text(encoding="utf-8"))
    head, *lines = map(json.loads, (LOOK / f"{method}.jsonl").read_text(encoding="utf-8").splitlines())
    if head["package"] != kept["package"]:
        raise SystemExit("these scores belong to another package")
    rows, rng, parts = {r["q"]: r for r in lines}, random.Random(SEED), {}
    if missing := kept["places"].keys() - rows.keys():
        raise SystemExit(f"{len(missing)} questions have no scores yet: the cloud run did not finish")
    gold = {"papers": {q: i | {"group": i["doc"]} for q, i in corpus.questions("dev").items()},
            **{b: {q: i for q, i in memory.questions(b, "dev", b == "s").items() if i["evidence"] and not i["refuse"]} for b in ("oracle", "s", "locomo")}}
    for part, asked in gold.items():
        old, new, sham = {}, {}, {}
        for q, i in asked.items():
            key = f"{part}/{q}"
            places, scores = kept["places"][key], rows[key]["scores"]
            old[q], new[q] = found(key, places, i), found(key, order(places[:len(scores)], scores), i)
            sham[q] = found(key, order(places[:len(scores)], rng.sample(scores, len(scores))), i)  # Control: the same scores, dealt out by chance.
        group, mine = {q: i["group"] for q, i in asked.items()}, [rows[f"{part}/{q}"] for q in asked]
        pick = lambda side, m: {q: r[m] for q, r in side.items()}  # noqa: E731
        parts[part] = {"old": {m: interval([(group[q], r[m]) for q, r in old.items()]) for m in next(iter(old.values()))},
                       "gain": {m: gain(pick(new, m), pick(old, m), group) for m in next(iter(old.values()))},
                       "control_scores_by_chance": gain(pick(sham, "read"), pick(old, "read"), group),
                       "seconds_median": statistics.median(r["seconds"] for r in mine), "tokens_median": statistics.median(r["tokens"] for r in mine),
                       "scores": {q: {"old": old[q]["read"], "new": new[q]["read"]} for q in asked}}
    if any(p["control_scores_by_chance"]["mean"] >= 0 for p in parts.values()):
        raise SystemExit("the control passed: scores dealt out by chance must do worse")
    read = {p: r["gain"]["read"] for p, r in parts.items()}
    checks = {"papers": read["papers"]["keep"],
              "notes": any(read[p]["keep"] for p in ("oracle", "locomo")) and all(read[p]["mean"] >= 0 for p in ("oracle", "s", "locomo"))}
    return {"split": "dev", **{k: v for k, v in head.items() if k != "package"}, "read": READ, "looked_at": {"papers": PASSAGES, "notes": NOTES}, "passed": checks,
            "summary": {p: {k: v for k, v in r.items() if k != "scores"} for p, r in parts.items()},
            "scores": {f"{p}/{q}": s for p, r in parts.items() for q, s in r["scores"].items()}}


def main(do: str, method: str) -> int:
    if do == "score":
        score(method)
        return 0
    result = judge(method)
    print(save(f"look-{method}", result, RESULTS), json.dumps({k: v for k, v in result.items() if k != "scores"}, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main(*sys.argv[1:]) if re.fullmatch(r"(score|judge) (rerank|match)", " ".join(sys.argv[1:])) else __doc__)
