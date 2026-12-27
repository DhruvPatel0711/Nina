"""Docling adapter: a file in, blocks with their place out."""
import io
import os
from functools import cache
from importlib.metadata import version
from pathlib import Path

from engine.core.contracts import BBox, Block, CellLocator, Document, PageLocator, ParagraphLocator, ParseResult, SlideLocator
from engine.docs.kinds import EXCEL, IMAGES, PDF, SLIDES, SUFFIX, WORD

ADAPTER = "3"
KINDS = {"title": "heading", "section_header": "heading", "text": "text", "paragraph": "text", "list_item": "list_item",
         "formula": "formula", "code": "code"}
ROWS = 20  # Rows of a sheet in one block, so a citation names the rows it comes from and not the whole sheet.
EMU = 12700  # PowerPoint's unit, in a point.
FEW = 20  # Letters. A page with a picture and fewer than this is taken for a scan.


def parser_version() -> str:
    return f"{version('docling')}+adapter{ADAPTER}"


@cache
def converter(ocr: bool):
    # Imported here because Docling takes seconds to load, and searching does not need it.
    os.environ.setdefault("HF_HOME", str(Path(__file__).parents[2] / "data/.cache/huggingface"))
    from docling.datamodel.accelerator_options import AcceleratorOptions
    from docling.datamodel.base_models import InputFormat
    from docling.datamodel.pipeline_options import PdfPipelineOptions, RapidOcrOptions
    from docling.document_converter import DocumentConverter, ImageFormatOption, PdfFormatOption

    # ONNX, because RapidOCR's PyTorch weights are old pickle files, which can run code when they are loaded.
    options = PdfPipelineOptions(accelerator_options=AcceleratorOptions(device="cpu", num_threads=8), do_ocr=ocr,
                                 ocr_options=RapidOcrOptions(backend="onnxruntime"))
    return DocumentConverter(allowed_formats=[InputFormat.PDF, InputFormat.IMAGE, InputFormat.DOCX, InputFormat.XLSX, InputFormat.PPTX],
                             format_options={InputFormat.PDF: PdfFormatOption(pipeline_options=options), InputFormat.IMAGE: ImageFormatOption(pipeline_options=options)})


def scanned(path: Path) -> bool:
    """Has any page a picture and almost no text? Text recognition would only slow the other files down and read the labels in their figures."""
    import pypdfium2
    from pypdfium2.raw import FPDF_PAGEOBJ_IMAGE
    pdf = pypdfium2.PdfDocument(path)
    try:
        return any(len("".join(page.get_textpage().get_text_range().split())) < FEW and any(True for _ in page.get_objects([FPDF_PAGEOBJ_IMAGE])) for page in pdf)
    finally:
        pdf.close()


def pixels(path: Path) -> tuple[int, int]:
    """The size of a picture as it is shown, after the turn a camera noted in it."""
    from PIL import Image
    with Image.open(path) as image:
        turned = image.getexif().get(274, 1) >= 5
        return image.size[::-1] if turned else image.size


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


def letters(column: int) -> str:
    """0 is A, 26 is AA."""
    name = ""
    while column >= 0:
        name, column = chr(65 + column % 26) + name, column // 26 - 1
    return name


def sheet_blocks(item, doc) -> list[Block]:
    """Docling gives every filled area of a sheet as a table. One cell alone is text. A long table is cut, and each part repeats the first row."""
    grid, box, sheet = cells(item.data), item.prov[0].bbox, item.parent.resolve(doc).name
    left, top, right = int(box.l), int(box.t), int(box.r) - 1

    def place(first: int, last: int) -> CellLocator:
        start, end = f"{letters(left)}{top + first + 1}", f"{letters(right)}{top + last + 1}"
        return CellLocator(sheet=sheet, cells=start if start == end else f"{start}:{end}")
    if len(grid) == 1 and sum(map(bool, grid[0])) == 1:
        return [Block(kind="text", text="".join(grid[0]), locator=place(0, 0))]
    parts = [(0, grid[:ROWS]), *((n, grid[n:n + ROWS]) for n in range(ROWS, len(grid), ROWS))]
    return [Block(kind="table", text="", table=[grid[0], *rows] if first else rows, locator=place(first, first + len(rows) - 1)) for first, rows in parts if any(map(any, rows))]


def whole(doc) -> list[tuple]:
    """(item, kind, text) in order. Docling cuts a Word paragraph wherever its style changes, such as at one bold word. Here it is one again.
    Docling also gives a styled table cell a second time, as text below its table. That copy is left out, but a table inside a cell stays."""
    out, last, table = [], None, None
    for item, level in doc.iterate_items():
        table = None if table is not None and level <= table else table
        if hasattr(item, "data"):
            table = level if table is None else table
        elif table is not None:
            continue
        text = getattr(item, "text", "") or getattr(item, "orig", "")
        group = item.parent.resolve(doc) if getattr(item, "parent", None) else None
        run = group.self_ref if group is not None and str(getattr(group, "label", "")) == "inline" else None
        if run and run == last:
            out[-1] = (*out[-1][:2], out[-1][2] + text)
        else:
            listed = run and str(getattr(group.parent.resolve(doc), "label", "")) == "list_item"
            out.append((item, "list_item" if listed else KINDS.get(str(item.label), "other"), text))
        last = run
    return out


def office_blocks(doc, media_type: str) -> list[Block]:
    """Word files have no pages, so their paragraphs and tables are numbered. Sheets have cells, and slides have places on them."""
    blocks: list[Block] = []
    for item, kind, text in whole(doc):
        if media_type == EXCEL:
            blocks += sheet_blocks(item, doc) if hasattr(item, "data") and item.prov else []
            continue
        grid = cells(item.data) if hasattr(item, "data") else None
        text = text.strip()
        if not text and not (grid and any(map(any, grid))):
            continue
        if media_type == WORD:
            place = ParagraphLocator(index=len(blocks))
        elif not item.prov:
            continue
        else:
            b = item.prov[0].bbox
            place = SlideLocator(slide=item.prov[0].page_no, bbox=BBox(left=max(0, b.l / EMU), top=max(0, b.t / EMU), right=max(0, b.r / EMU), bottom=max(0, b.b / EMU)))
        blocks.append(Block(kind="table", text="", table=grid, locator=place) if grid else Block(kind=kind, text=text, locator=place))
    return blocks


def in_pixels(blocks: list[Block], size: tuple[float, float], shown: tuple[int, int]) -> list[Block]:
    """Docling measures a picture in points, by a resolution that the file may state. A page shows its pixels."""
    x, y = shown[0] / size[0], shown[1] / size[1]
    out = []
    for b in blocks:
        box = b.locator.bbox
        out.append(b.model_copy(update={"locator": PageLocator(page=1, bbox=BBox(left=box.left * x, top=box.top * y, right=box.right * x, bottom=box.bottom * y))}))
    return out


def parse(document: Document, path: Path) -> ParseResult:
    from docling.datamodel.base_models import DocumentStream
    kind = document.media_type
    ocr = kind in IMAGES or (kind == PDF and scanned(path))
    # Every file is stored under one ending, so Docling is told the real one.
    result = converter(ocr).convert(DocumentStream(name=f"file{SUFFIX[kind]}", stream=io.BytesIO(path.read_bytes())))
    blocks = office_blocks(result.document, kind) if kind in (WORD, EXCEL, SLIDES) else to_blocks(result.document)
    if kind in IMAGES and blocks:
        size = result.document.pages[1].size
        blocks = in_pixels(blocks, (size.width, size.height), pixels(path))
    if not blocks:
        raise ValueError("no text found")
    return ParseResult(doc_id=document.doc_id, version=document.version, parser="docling+ocr" if ocr else "docling", parser_version=parser_version(),
                       blocks=blocks, warnings=[e.error_message for e in result.errors])
