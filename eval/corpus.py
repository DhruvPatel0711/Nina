"""The benchmark's own sections as an index, cut by the app's own chunker. Gold names sections, so techniques are compared here."""
import json
import re
from datetime import UTC, datetime
from pathlib import Path

from engine.core.contracts import Access, Block, DataClass, Document, ParagraphLocator, ParseResult
from engine.core.models import ModelClient
from engine.core.store import Store
from engine.docs.chunk import chunk
from eval.library import ROOT, USER, papers

GOLD = ROOT / "data/evaluation_only/rag/vectara"
WORK = ROOT / "data/eval"  # Ignored by git: it holds benchmark text.


def blocks(section: dict) -> list[Block]:
    """Headings, paragraphs and tables. Tables are stored beside the text, which only names them; pictures are left out."""
    place = ParagraphLocator(index=section["section_id"])
    out = []
    for part in re.split(r"\n\s*\n|(?=!\[)|(?<=\))\n", section["text"]):
        part = part.strip()
        if name := re.match(r"!\[(\w+)", part):
            rows = [[c.strip() for c in line.strip().strip("|").split("|")] for line in section["tables"].get(name[1], "").splitlines()
                    if not re.fullmatch(r"[\s|:-]*", line)]
            if rows:
                out.append(Block(kind="table", text="", table=rows, locator=place))
        elif part.startswith("#"):
            head, _, rest = part.partition("\n")
            out.append(Block(kind="heading", text=head.lstrip("# ") or "-", locator=place))
            if rest.strip():
                out.append(Block(kind="text", text=rest.strip(), locator=place))
        elif part:
            out.append(Block(kind="text", text=part, locator=place))
    return out


def build(embed_model: str, context: bool = False) -> Store:
    """Index all 110 papers. Papers already done are skipped, so it can be stopped. context: put the paper's title before each chunk."""
    store = Store(WORK / f"sections-{re.sub(r'\W+', '_', embed_model)}{'-context' if context else ''}")
    models = ModelClient(embed_model=embed_model)
    done = {r["doc_id"] for r in store.db.execute("SELECT DISTINCT doc_id FROM chunks")}
    for p in papers():
        if p["doc_id"] in done:
            continue
        paper = json.loads((ROOT / p["corpus_json"]).read_text(encoding="utf-8"))
        doc = Document(doc_id=p["doc_id"], version="benchmark", filename=p["doc_id"], media_type="application/json",
                       access=Access(owner_id=USER, data_class=DataClass.PUBLIC), ingested_at=datetime.now(UTC))
        parsed = ParseResult(doc_id=doc.doc_id, version=doc.version, parser="benchmark", parser_version="1",
                             blocks=[b for s in paper["sections"] for b in blocks(s)])
        chunks = chunk(doc, parsed)
        title = " ".join(paper["title"].split())
        texts = [f"{title}\n{c.text}" if context else c.text for c in chunks]
        store.add_document(doc)
        store.replace_chunks(doc.doc_id, embed_model, chunks, models.embed(texts, "search_document", DataClass.PUBLIC), texts)
    return store


def questions(split: str) -> dict[str, dict]:
    """Question ID to text, type, source and the gold paper and section."""
    def load(name):
        return json.loads((GOLD / f"{split}_{name}.json").read_text(encoding="utf-8"))
    gold = load("qrels")
    return {q: {**v, "doc": gold[q]["doc_id"], "section": gold[q]["section_id"]} for q, v in sorted(load("queries").items())}
