"""Join blocks into chunks for the index. Every chunk keeps the page and box of each block inside it."""
import re

from engine.core.contracts import Block, Chunk, Document, ParseResult, SourceRef, stable_id

CHUNKER = "1"
# Characters, about 400 tokens of prose. The embedding model takes 2,048 tokens, which leaves room for dense formulas.
LIMIT = 1500


def split(text: str) -> list[str]:
    """Cut long text at a sentence end if possible, then at a space, then anywhere."""
    parts = []
    while len(text) > LIMIT:
        ends = [m.end() for m in re.finditer(r"[.!?]\s+", text[:LIMIT])]
        cut = ends[-1] if ends and ends[-1] > LIMIT // 3 else text.rfind(" ", 1, LIMIT)
        cut = cut if cut > 0 else LIMIT
        parts.append(text[:cut].strip())
        text = text[cut:].strip()
    return [*parts, text] if text else parts


def pieces(block: Block) -> list[tuple[str, str]]:
    """(text to index, words as they stand on the page) for each part of a block."""
    if block.table is None:
        return [(p, p) for p in split(block.text)]
    groups, size = [[]], 0
    for row in block.table:
        line = len(" | ".join(row))
        if groups[-1] and size + line > LIMIT:
            groups.append([])
            size = 0
        groups[-1].append(row)
        size += line + 1
    out = []
    for rows in groups:
        shown = "\n".join(" | ".join(r) for r in rows)
        plain = " ".join(c for r in rows for c in r if c)
        if plain:
            # Only a single row longer than the limit still needs cutting here.
            out += [(shown, plain)] if len(shown) <= LIMIT + len(rows) else [(p, p) for p in split(plain)]
    return out


def chunk(document: Document, parsed: ParseResult) -> list[Chunk]:
    chunks: list[Chunk] = []
    heading: list[tuple[str, SourceRef]] = []
    body: list[tuple[str, SourceRef]] = []

    def flush():
        if body:
            items = [*heading, *body]
            text = "\n".join(t for t, _ in items)
            chunks.append(Chunk(chunk_id=stable_id("chunk", document.doc_id, str(len(chunks)), text), text=text,
                                sources=[s for _, s in items], access=document.access))
            body.clear()

    for block in parsed.blocks:
        parts = [(text, SourceRef(doc_id=document.doc_id, version=document.version, locator=block.locator, snippet=snippet))
                 for text, snippet in pieces(block)]
        if block.kind == "heading":
            flush()
            heading = parts[:1]  # Repeated in each chunk of its section, so a chunk makes sense alone.
            continue
        for part in parts:
            if body and sum(len(t) + 1 for t, _ in body) + len(part[0]) > LIMIT:
                flush()
            body.append(part)
    flush()
    return chunks
