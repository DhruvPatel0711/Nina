"""Does a model answer from memory instead of from the notes? python -m eval.recall MODEL [MODEL ...]

The benchmarks are public, so a model may have seen them in its training. Two checks on dev:
closed book: the same questions with no notes at all. A model that remembers the benchmark still gets them right.
changed facts: the number that answers the question is replaced in every note. A model that reads gives the new number, one that remembers the old.
"""
import json
import random
import re
import sys

from pydantic import BaseModel

from engine.core.contracts import ContextBundle
from engine.core.models import ModelClient, ModelError
from engine.memory import notes
from engine.rag import answer as rag
from eval.answer_model import chosen
from eval.memory import NUMBERS, PUBLIC, RESULTS, WORK, Models, build, questions, right, words
from eval.runs import SEED, interval, save

READ = ("knowledge-update", "single-session-user")  # Kinds whose answer stands in a note. The others need sums or dates.
SYSTEM = "Answer the question in one short sentence. If you do not know, give your best guess. Never reply that you do not know."


class Guess(BaseModel):
    answer: str


def forms(number: str) -> str:
    """A pattern for a number as digits, with or without a comma, or as a word."""
    ways = [number, f"{int(number):,}", *(w for w, d in NUMBERS.items() if d == number)]
    return rf"(?<![\w.:,/-])(?:{'|'.join(map(re.escape, dict.fromkeys(ways)))})(?![\w:/]|[.,]\d)"


def changed(gold: str, context: ContextBundle, evidence: list[str], rng: random.Random) -> tuple[ContextBundle, str, str] | None:
    """The context with another number in place of the answer, the old number and the new one. None if the answer is not one number in an evidence note."""
    numbers = {w for w in words(gold) if w[0].isdigit()}
    if len(numbers) != 1 or not (old := numbers.pop()).isdigit():
        return None
    if not any(re.search(forms(old), m.content, re.I) for m in context.memories if m.sources[0].doc_id in evidence):
        return None
    there = {w for m in context.memories for w in words(m.content)}
    low, high = 10 ** (len(old) - 1), 10 ** len(old) - 1
    free = [n for n in range(max(low, int(old) // 2, 2), min(high, int(old) * 2 + 9) + 1) if str(n) not in there]
    if not free:
        return None
    new = str(rng.choice(free))
    swapped = [m.model_copy(update={"content": re.sub(forms(old), new, m.content, flags=re.I)}) for m in context.memories]
    return context.model_copy(update={"memories": swapped}), old, new


def verdict(text: str, abstained: bool, old: str, new: str) -> str:
    said = set(words(text))
    return "refused" if abstained else "new number" if new in said else "old number" if old in said else "other"


def closed_book(models: ModelClient) -> dict[str, dict]:
    """The questions of the comparison that have an answer. The control scores each guess against another question's gold of the same kind."""
    asked = {k: i for k, i in chosen().items() if not i["refuse"]}
    said = {}
    for k, i in asked.items():
        try:
            said[k] = Guess.model_validate(models.chat(SYSTEM, i["question"], Guess.model_json_schema(), PUBLIC, "recall")).answer
        except ModelError:
            said[k] = ""
    keys, out = list(asked), {}
    for n, k in enumerate(keys):
        other = next((o for o in keys[n + 1:] + keys[:n] if asked[o]["kind"] == asked[k]["kind"] and asked[o]["gold"] != asked[k]["gold"]), None)
        out[k] = {"group": asked[k]["group"], "kind": asked[k]["kind"], "right": right(asked[k]["gold"], said[k]), "another_gold": bool(other and right(asked[other]["gold"], said[k]))}
    return out


def run(names: list[str]) -> dict:
    finder, rng, contexts = Models(cache=WORK / "calls.db"), random.Random(SEED), {}
    store, _ = build("oracle", "dev", finder, False)
    for q, i in questions("oracle", "dev", False).items():
        if i["kind"] in READ and not i["refuse"] and any(w[0].isdigit() for w in words(i["gold"])):
            hits = notes.search(store, finder, i["question"], i["history"], PUBLIC, k=rag.NOTES)
            before = rag.assemble(i["question"], i["history"], [], hits, rag.TOKEN_BUDGET)
            if made := changed(i["gold"], before, i["evidence"], rng):
                contexts[q] = (i, before, *made)
    store.close()
    out = {"split": "dev", "questions_with_a_changed_number": len(contexts), "summary": {}, "scores": {}}
    for name in names:
        models, rows = Models(chat_model=name, cache=WORK / "calls.db"), {}
        for q, (i, before, after, old, new) in contexts.items():
            row = {}
            for side, context in (("as_it_is", before), ("changed", after)):
                got, _ = rag.answer(models, context, i["today"])
                row[side] = verdict(got.text, got.abstained, old, new)
            rows[q] = row
            print(name, q, old, new, row, flush=True)
        guesses = closed_book(models)
        count = lambda side: {v: sum(r[side] == v for r in rows.values()) for v in ("old number", "new number", "refused", "other")}  # noqa: E731, B023
        pairs = lambda field: interval([(g["group"], float(g[field])) for g in guesses.values()])  # noqa: E731, B023
        out["summary"][name] = {"as_it_is": count("as_it_is"), "changed": count("changed"), "closed_book_right": pairs("right"), "closed_book_right_by_chance": pairs("another_gold")}
        out["scores"] |= {f"{name}/changed/{q}": r for q, r in rows.items()} | {f"{name}/closed/{k}": g for k, g in guesses.items()}
    return out


if __name__ == "__main__":
    if not sys.argv[1:]:
        sys.exit(__doc__)
    result = run(sys.argv[1:])
    print(save("recall", result, RESULTS), json.dumps(result["summary"], indent=1))
