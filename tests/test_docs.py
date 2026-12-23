from datetime import UTC, datetime
from types import SimpleNamespace as NS

from engine.core.contracts import Access, Block, Document, ParseResult
from engine.docs.chunk import LIMIT, chunk, split
from engine.docs.parse import to_blocks

DOC = Document(doc_id="d", version="v", filename="f.pdf", media_type="application/pdf", ingested_at=datetime.now(UTC),
               access=Access(owner_id="ana", data_class="public"))


class Box(NS):
    """Docling's box, counted from the bottom left as PDFs do."""
    def to_top_left_origin(self, height):
        return NS(l=self.l, r=self.r, t=height - self.t, b=height - self.b)


def prov(page, span=(0, 0), top=700, bottom=600):
    return NS(page_no=page, charspan=span, bbox=Box(l=10, r=90, t=top, b=bottom))


def docling(*items, in_figure=()):
    for n, i in enumerate([*items, *in_figure]):
        i.self_ref = n
    return NS(pages={n: NS(size=NS(height=800)) for n in (1, 2)},
              iterate_items=lambda traverse_pictures=False: [(i, 0) for i in [*items, *(in_figure if traverse_pictures else ())]])


def parsed(*blocks):
    where = {"kind": "page", "page": 1}
    return ParseResult(doc_id="d", version="v", parser="p", parser_version="1",
                       blocks=[Block(kind=k, text="" if k == "table" else t, table=t if k == "table" else None, locator=where)
                               for k, t in blocks])


def test_text_over_a_page_break_becomes_one_block_per_page():
    got = to_blocks(docling(NS(label="text", text="First half. Second half.", orig="", prov=[prov(1, (0, 11)), prov(2, (12, 24))])))
    assert [(b.text, b.locator.page) for b in got] == [("First half.", 1), ("Second half.", 2)]


def test_boxes_are_measured_from_the_top():
    box = to_blocks(docling(NS(label="text", text="x", orig="x", prov=[prov(1)])))[0].locator.bbox
    assert (box.left, box.top, box.right, box.bottom) == (10, 100, 90, 200)


def test_formula_falls_back_to_raw_characters_and_empty_items_are_skipped():
    got = to_blocks(docling(NS(label="formula", text="", orig="E = mc2", prov=[prov(1)]), NS(label="text", text=" ", orig="", prov=[prov(1)]),
                            NS(label="text", text="no place", orig="", prov=[])))
    assert [(b.kind, b.text) for b in got] == [("formula", "E = mc2")]


def test_merged_table_cell_is_kept_once():
    def cell(text, row, col):
        return NS(text=text, start_row_offset_idx=row, start_col_offset_idx=col)
    wide = cell("Energy", 0, 0)
    table = NS(label="table", prov=[prov(1)], data=NS(grid=[[wide, wide], [cell("1", 1, 0), cell("2", 1, 1)]]))
    assert to_blocks(docling(table))[0].table == [["Energy", ""], ["1", "2"]]


def test_labels_inside_a_figure_are_dropped_but_its_caption_stays():
    got = to_blocks(docling(NS(label="text", text="Body.", orig="", prov=[prov(1)]),
                            in_figure=[NS(label="text", text="0.33", orig="", prov=[prov(1)]),
                                       NS(label="caption", text="Fig. 1. Method.", orig="", prov=[prov(1)])]))
    assert [b.text for b in got] == ["Body.", "Fig. 1. Method."]


def test_split_loses_no_words_and_respects_the_limit():
    text = "One sentence here. " * 300 + "x" * (LIMIT * 2)
    parts = split(text)
    assert all(0 < len(p) <= LIMIT for p in parts)
    assert "".join("".join(parts).split()) == "".join(text.split())


def test_chunks_repeat_their_heading_and_keep_every_source():
    got = chunk(DOC, parsed(("heading", "Methods"), ("text", "a " * 600), ("text", "b " * 600), ("heading", "Results"), ("text", "c")))
    assert [c.sources[0].snippet for c in got] == ["Methods", "Methods", "Results"]
    assert [len(c.sources) for c in got] == [2, 2, 2]
    assert len({c.chunk_id for c in got}) == 3


def test_table_snippet_holds_only_words_from_the_page():
    c, = chunk(DOC, parsed(("table", [["Year", "Total"], ["2024", ""]])))
    assert c.text == "Year | Total\n2024 | " and c.sources[0].snippet == "Year Total 2024"


def test_long_table_is_cut_between_rows():
    got = chunk(DOC, parsed(("table", [[f"row{n}", "y" * 100] for n in range(40)])))
    assert len(got) > 1 and [f"row{n} |" in "\n".join(c.text for c in got) for n in range(40)] == [True] * 40
