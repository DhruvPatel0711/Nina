"""Docling adapter: a PDF in, blocks with a page and a box out."""
import os
from functools import cache
from importlib.metadata import version
from pathlib import Path

from engine.core.contracts import BBox, Block, Document, PageLocator, ParseResult

ADAPTER = "2"
KINDS = {"title": "heading", "section_header": "heading", "text": "text", "paragraph": "text", "list_item": "list_item",
         "formula": "formula", "code": "code"}


def parser_version() -> str:
    return f"{version('docling')}+adapter{ADAPTER}"


@cache
def converter():
    # Imported here because Docling takes seconds to load, and searching does not need it.
    os.environ.setdefault("HF_HOME", str(Path(__file__).parents[2] / "data/.cache/huggingface"))
    from docling.datamodel.accelerator_options import AcceleratorOptions
    from docling.datamodel.base_models import InputFormat
    from docling.datamodel.pipeline_options import PdfPipelineOptions
    from docling.document_converter import DocumentConverter, PdfFormatOption

    # shortcut: no OCR, so scans are refused; turn it on when stage 6 adds scans.
    options = PdfPipelineOptions(accelerator_options=AcceleratorOptions(device="cpu", num_threads=8), do_ocr=False)
    return DocumentConverter(allowed_formats=[InputFormat.PDF],
                             format_options={InputFormat.PDF: PdfFormatOption(pipeline_options=options)})


def locator(prov, doc) -> PageLocator:
    b = prov.bbox.to_top_left_origin(doc.pages[prov.page_no].size.height)
    left, top = max(0, b.l), max(0, b.t)
    return PageLocator(page=prov.page_no, bbox=BBox(left=left, top=top, right=max(left, b.r), bottom=max(top, b.b)))


def cells(data) -> list[list[str]]:
    """Docling repeats a merged cell's text in every place it covers. Keep it once, as on the page."""
    return [["" if (c.start_row_offset_idx, c.start_col_offset_idx) != (r, n) else c.text.strip() for n, c in enumerate(row)]
            for r, row in enumerate(data.grid)]


def to_blocks(doc) -> list[Block]:
    """Blocks in reading order. Text that runs over a column or page break becomes one block per place."""
    blocks = []
    outside_figures = {item.self_ref for item, _ in doc.iterate_items()}
    for item, _ in doc.iterate_items(traverse_pictures=True):
        # One figure can hold hundreds of loose labels ("0.33", "t1"). Only its caption reads as text.
        if not item.prov or (item.self_ref not in outside_figures and str(item.label) != "caption"):
            continue
        if hasattr(item, "data"):
            grid = cells(item.data)
            if any(any(row) for row in grid):
                blocks.append(Block(kind="table", text="", table=grid, locator=locator(item.prov[0], doc)))
            continue
        # Docling leaves a formula's text empty and keeps the raw characters in orig.
        text = getattr(item, "text", "") or getattr(item, "orig", "")
        for prov in item.prov:
            part = (text[slice(*prov.charspan)] if len(item.prov) > 1 else text).strip()
            if part:
                blocks.append(Block(kind=KINDS.get(str(item.label), "other"), text=part, locator=locator(prov, doc)))
    return blocks


def parse(document: Document, path: Path) -> ParseResult:
    result = converter().convert(path)
    blocks = to_blocks(result.document)
    if not blocks:
        raise ValueError("no text found; scanned PDFs are not supported yet")
    return ParseResult(doc_id=document.doc_id, version=document.version, parser="docling", parser_version=parser_version(),
                       blocks=blocks, warnings=[e.error_message for e in result.errors])
