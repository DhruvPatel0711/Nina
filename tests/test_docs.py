from datetime import UTC, datetime
from types import SimpleNamespace as NS

import pytest

from engine.core.contracts import Access, Block, Document, ParseResult
from engine.docs.chunk import LIMIT, chunk, split
from engine.docs import kinds
from engine.docs.parse import ROWS, in_pixels, letters, office_blocks, to_blocks
from fakes import office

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


def test_a_file_is_known_by_what_is_in_it(monkeypatch):
    for body, kind in ((b"\x89PNG\r\n\x1a\n..", kinds.PNG), (b"\xff\xd8\xff..", kinds.JPEG), (office("word/document.xml"), kinds.WORD),
                       (office("xl/workbook.xml"), kinds.EXCEL), (office("ppt/presentation.xml"), kinds.SLIDES)):
        assert kinds.media_type(body) == kind
    monkeypatch.setattr(kinds, "UNPACKED", 1000)
    with pytest.raises(kinds.Unreadable, match="unpacks"):
        kinds.media_type(office("word/document.xml", size=1001))


def sheet(rows, left=0, top=0, name="Costs"):
    grid = [[NS(text=c, start_row_offset_idx=r, start_col_offset_idx=n) for n, c in enumerate(row)] for r, row in enumerate(rows)]
    return NS(label="table", data=NS(grid=grid), prov=[NS(page_no=1, bbox=NS(l=left, t=top, r=left + len(rows[0]), b=top + len(rows)))],
              parent=NS(resolve=lambda doc: NS(name=name)))


def office_doc(*items):
    return NS(iterate_items=lambda: [(i, 0) for i in items])


def test_a_sheet_is_cited_by_its_cells_and_a_long_one_in_parts_with_its_first_row():
    rows = [["Item", "Price"], *([f"i{n}", str(n)] for n in range(ROWS + 4))]
    note, first, rest = office_blocks(office_doc(sheet([["Prices in euros"]], left=1, top=1), sheet(rows, left=2, top=6)), kinds.EXCEL)
    assert (note.kind, note.text, note.locator.cells) == ("text", "Prices in euros", "B2")
    assert (first.locator.sheet, first.locator.cells, rest.locator.cells) == ("Costs", "C7:D26", "C27:D31")
    assert first.table == rows[:ROWS] and rest.table == [rows[0], *rows[ROWS:]]
    assert [letters(n) for n in (0, 25, 26, 701, 702)] == ["A", "Z", "AA", "ZZ", "AAA"]


def test_word_parts_are_numbered_and_slides_have_places_in_points():
    title, empty, body = (NS(label=k, text=t, orig="", prov=[]) for k, t in (("title", "Moths"), ("text", " "), ("text", "They fly.")))
    assert [(b.kind, b.locator.index) for b in office_blocks(office_doc(title, empty, body), kinds.WORD)] == [("heading", 0), ("text", 1)]
    title.prov = [NS(page_no=2, bbox=NS(l=12700, t=25400, r=127000, b=254000))]
    place = office_blocks(office_doc(title, body), kinds.SLIDES)[0].locator
    assert (place.slide, place.bbox.left, place.bbox.bottom) == (2, 1, 20)


def test_a_word_paragraph_with_one_bold_word_stays_one_paragraph():
    body, point = NS(label="unspecified", self_ref="#/body"), NS(label="list_item", text="", orig="", prov=[])

    def runs(name, parent, *texts):
        group = NS(label="inline", self_ref=name, parent=NS(resolve=lambda doc: parent))
        return [NS(label="text", text=t, orig=t, prov=[], parent=NS(resolve=lambda doc: group)) for t in texts]
    got = office_blocks(office_doc(*runs("#/groups/0", body, "Moths like ", "amber", " light."), point, *runs("#/groups/1", point, "Owls ", "do not.")), kinds.WORD)
    assert [(b.kind, b.text, b.locator.index) for b in got] == [("text", "Moths like amber light.", 0), ("list_item", "Owls do not.", 1)]


def test_a_styled_table_cell_is_not_read_twice():
    grid = NS(label="table", data=NS(grid=[[NS(text="Lamp", start_row_offset_idx=0, start_col_offset_idx=0)]]), prov=[])
    copy, after = (NS(label="text", text=t, orig=t, prov=[]) for t in ("Lamp", "Next."))
    got = office_blocks(NS(iterate_items=lambda: [(grid, 1), (copy, 3), (grid, 3), (after, 1)]), kinds.WORD)
    assert [(b.kind, b.text, b.locator.index) for b in got] == [("table", "", 0), ("table", "", 1), ("text", "Next.", 2)]


def test_places_in_a_picture_are_in_its_pixels():
    block, = to_blocks(docling(NS(label="text", text="x", orig="x", prov=[prov(1)])))
    box = in_pixels([block], (100, 800), (200, 2400))[0].locator.bbox
    assert (box.left, box.top, box.right, box.bottom) == (20, 300, 180, 600)
