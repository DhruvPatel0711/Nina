"""Do pictures of pages find what the text search misses? python -m eval.page_images judge, on dev only.

The scores of questions against pages come from the cloud (eval/pages_cloud.py). The text side is the search of the app over the same
110 PDFs. The free way is a word search over whole pages, without any picture. The benchmark names a section and not a page, so the pages of a section are found by its words.
"""
import json
import re
import sqlite3
import unicodedata
from collections import Counter
from functools import cache

from engine.core import ranks
from engine.core.store import any_word
from eval.corpus import ROOT, blocks, papers, questions
from eval.runs import gain, interval, save

LOOK, RESULTS = ROOT / "data/eval/look/pages", ROOT / "eval/results/stage6"
PAPERS = "data/raw/vectara_open_ragbench/revision_63f6b052ff83/pdfs"
READ, POOL = 5, 50
RUN, STEP = 24, 12  # Letters in one piece of a section, and from one piece to the next.
SHARE = 0.2  # A page that holds this much of a section is one of its pages.


def letters(text: str) -> str:
    return re.sub(r"[\W_]+", "", unicodedata.normalize("NFKC", text)).lower()


def pages_of(section: list[str], pages: list[str]) -> list[int]:
    """Pages, from 1, that hold at least a fifth of a section's pieces. A long section covers more pages, so also the page with the most, if that is a tenth."""
    pieces = [t[i:i + RUN] for t in map(letters, section) for i in range(0, max(1, len(t) - RUN + 1), STEP) if len(t) >= RUN]
    if not pieces:
        return []
    share = [sum(p in page for p in pieces) / len(pieces) for page in pages]
    best = max(share)
    return [n for n, s in enumerate(share, 1) if s >= SHARE or (s == best >= SHARE / 2)]


@cache
def pdf_pages(paper: str) -> list[str]:
    import pypdfium2
    pdf = pypdfium2.PdfDocument(ROOT / PAPERS / f"{paper}.pdf")
    return [p.get_textpage().get_text_range() for p in pdf]


def gold(asked: dict[str, dict]) -> dict[str, set]:
    paths, out = {p["doc_id"]: p["corpus_json"] for p in papers()}, {}
    for q, i in asked.items():
        section = next(s for s in json.loads((ROOT / paths[i["doc"]]).read_text(encoding="utf-8"))["sections"] if s["section_id"] == i["section"])
        text = [b.text or " ".join(c for row in b.table for c in row) for b in blocks(section) if b.kind != "heading"]
        out[q] = {(i["doc"], n) for n in pages_of(text, [letters(t) for t in pdf_pages(i["doc"])])}
    return out


def by_text(asked: dict[str, dict]) -> dict[str, list]:
    """The pages of the passages the app finds, each page once, best first. A passage counts as the page that holds most of it."""
    from engine.core.contracts import DataClass
    from engine.core.models import ModelClient
    from engine.core.store import Store
    from engine.rag.search import search
    from engine.service import PLAN
    from eval.corpus import WORK
    from eval.library import STORAGE, USER
    store, models = Store(STORAGE), ModelClient(cache=WORK / "calls.db")
    names = {d["doc_id"]: d["filename"].removesuffix(".pdf") for d in store.documents(USER)}
    out = {}
    for q, i in asked.items():
        hits = search(store, models, i["query"], USER, DataClass.PUBLIC, PLAN)[-1].hits
        found = []
        for e in hits:
            size = Counter()
            for s in e.chunk.sources:
                size[s.locator.page] += len(s.snippet)
            found.append((names[e.chunk.sources[0].doc_id], max(size, key=size.get)))
        out[q] = list(dict.fromkeys(found))[:POOL]
    store.close()
    return out


def by_words(asked: dict[str, dict], pages: dict[str, list[str]]) -> dict[str, list]:
    """The free way: the app's kind of word search, over the whole text of each page."""
    db = sqlite3.connect(":memory:")
    db.execute("CREATE VIRTUAL TABLE pages USING fts5(paper UNINDEXED, page UNINDEXED, text, tokenize='porter unicode61')")
    db.executemany("INSERT INTO pages VALUES (?,?,?)", [(p, n, t) for p, texts in pages.items() for n, t in enumerate(texts, 1)])
    return {q: db.execute("SELECT paper, page FROM pages WHERE pages MATCH ? ORDER BY bm25(pages) LIMIT ?", (any_word(i["query"]), POOL)).fetchall() for q, i in asked.items()}


def by_image(asked: list[str]) -> dict[str, list]:
    lines = list({(x := json.loads(line))["key"]: x for line in (LOOK / "images.jsonl").read_text(encoding="utf-8").splitlines()}.values())
    if bad := [x["key"] for x in lines if "error" in x]:
        raise SystemExit(f"papers without scores: {bad}")
    if missing := {p["doc_id"] for p in papers()} - {x["key"] for x in lines}:
        raise SystemExit(f"{len(missing)} papers are missing: the cloud run did not finish")
    return {q: [(d, n) for _, d, n in sorted(((v, x["key"], n) for x in lines for n, v in enumerate(x["scores"][at], 1)), reverse=True)[:POOL]] for at, q in enumerate(asked)}


def together(a: list, b: list) -> list:
    return list(ranks.fuse([a, b]))


def judge(asked: dict[str, dict], right: dict[str, set], text: dict[str, list], image: dict[str, list], words: dict[str, list]) -> dict:
    known = [q for q in asked if right[q]]
    order = [*known[1:], *known[:1]]
    lists = {"text": text, "image": image, "both": {q: together(text[q], image[q]) for q in known},
             "free": {q: together(text[q], words[q]) for q in known},
             "control": {q: together(text[q], image[o]) for q, o in zip(known, order)}}  # The pictures found for another question.
    marks = {name: {q: float(bool(right[q] & set(found[q][:READ]))) for q in known} for name, found in lists.items()}
    paper = {q: asked[q]["doc"] for q in known}
    groups = {"all": known, "about an image": [q for q in known if "image" in asked[q]["source"]], "about text only": [q for q in known if asked[q]["source"] == "text"]}

    def against(old: str, *new: str) -> dict:
        return {g: {n: gain({q: marks[n][q] for q in qs}, {q: marks[old][q] for q in qs}, paper) for n in new} for g, qs in groups.items()}
    to_text, to_free = against("text", "image", "both", "free", "control"), against("free", "both")
    rules = {"better_than_text": to_text["all"]["both"]["keep"], "no_loss_on_text_questions": to_text["about text only"]["both"]["mean"] >= 0,
             "better_than_the_free_way": to_free["all"]["both"]["keep"], "control_fails": not to_text["all"]["control"]["keep"]}
    return {"kept": all(rules.values()), "rules": rules, "measure": f"page@{READ}", "questions": len(asked), "without_a_page": len(asked) - len(known),
            "summary": {g: {n: interval([(paper[q], m[q]) for q in qs]) for n, m in marks.items()} for g, qs in groups.items()},
            "against_text": to_text, "against_the_free_way": to_free,
            "scores": {q: [int(m[q]) for m in marks.values()] for q in known}}


def main() -> None:
    asked = questions("dev")
    sent = json.loads((LOOK / "package.json").read_text(encoding="utf-8"))["questions"]
    if [q["id"] for q in sent] != list(asked):
        raise SystemExit("these results belong to other questions")
    result = judge(asked, gold(asked), by_text(asked), by_image(list(asked)), by_words(asked, {p["doc_id"]: pdf_pages(p["doc_id"]) for p in papers()}))
    print(save("page-images", {"split": "dev", **result}, RESULTS))
    print(json.dumps({k: v for k, v in result.items() if k != "scores"}, indent=1))


if __name__ == "__main__":
    main()
