import json

import build_synthetic_docs as syn
import pypdfium2
import pytest
from docx import Document as Docx

from engine.core.contracts import Block


@pytest.fixture(scope="module")
def built(tmp_path_factory):
    d = tmp_path_factory.mktemp("syn")
    mp = pytest.MonkeyPatch()
    mp.setattr(syn, "OUT", d / "files")
    mp.setattr(syn, "GOLD", d / "gold.json")
    syn.main()
    mp.undo()
    return d / "files", json.loads((d / "gold.json").read_text())


def test_committed_gold_matches_generator(built):
    assert built[1] == json.loads(syn.GOLD.read_text(encoding="utf-8"))


def test_gold_blocks_follow_the_contract(built):
    for r in built[1]:
        for b in r["blocks"]:
            Block.model_validate(b)


def test_pdf_boxes_surround_their_text(built):
    files, gold = built
    for r in (g for g in gold if g["kind"].startswith("pdf")):
        doc = pypdfium2.PdfDocument(files / r["file"])
        for b in r["blocks"]:
            box, page = b["locator"]["bbox"], doc[b["locator"]["page"] - 1]
            h = page.get_height()
            text = page.get_textpage().get_text_bounded(box["left"] - 1, h - box["bottom"] - 3, box["right"] + 1, h - box["top"] + 3)
            want = b["text"].split() or [c for row in b["table"] for v in row for c in v.split()]
            assert text.split() == want


def test_scans_have_no_text_layer(built):
    files, gold = built
    for r in (g for g in gold if g["kind"].startswith("scan")):
        assert not pypdfium2.PdfDocument(files / r["file"])[0].get_textpage().get_text_range().strip()


def test_docx_index_points_at_the_block(built):
    files, gold = built
    for r in (g for g in gold if g["kind"] == "docx"):
        body = list(Docx(files / r["file"]).iter_inner_content())
        for b in r["blocks"]:
            item = body[b["locator"]["index"]]
            assert [[c.text for c in row.cells] for row in item.rows] == b["table"] if b["kind"] == "table" else item.text == b["text"]
