"""Generate 20 synthetic documents whose correct parse is known exactly.

Files go to data/synthetic/ (regenerated, not committed). Gold goes to eval/gold/documents.json.
Text, tables, reading order and locators come from the same objects that draw the file.
"""
from __future__ import annotations

import json
import random
from pathlib import Path

import pypdfium2
from docx import Document as Docx
from openpyxl import Workbook
from PIL import Image, ImageChops, ImageEnhance, ImageFilter
from pptx import Presentation
from pptx.util import Inches
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.pdfgen.canvas import Canvas
from reportlab.platypus import Paragraph, Table

SEED = 20261221
ROOT = Path(__file__).resolve().parents[1]
OUT, GOLD = ROOT / "data/synthetic", ROOT / "eval/gold/documents.json"
STYLES = getSampleStyleSheet()

SITES = ["Aldermoor", "Brackwater", "Corvane", "Dunfell", "Eskmouth", "Farrowby", "Glenhythe", "Harrowick"]
PEOPLE = ["Mara Voss", "Ishan Rao", "Lena Okafor", "Tomas Brandt", "Yuki Arai", "Priya Nair", "Owen Hale"]
ITEMS = ["Valve kit", "Filter pack", "Drive belt", "Sensor board", "Pump seal", "Relay unit", "Hose clamp", "Bearing set"]


def content(rng: random.Random, sections: int) -> tuple[list[list[dict]], dict[str, str]]:
    """Return sections (one per page, sheet or slide) and the key fields they contain."""
    fields = {"report_id": f"NR-{rng.randint(1000, 9999)}", "site": rng.choice(SITES), "inspector": rng.choice(PEOPLE),
              "inspection_date": f"{rng.randint(1, 28):02d}/{rng.randint(1, 12):02d}/2025"}
    out = []
    for n in range(sections):
        site, person = rng.choice(SITES), rng.choice(PEOPLE)
        rows = [["Item", "Quantity", "Unit price", "Total"]]
        for item in rng.sample(ITEMS, rng.randint(3, 6)):
            q, price = rng.randint(1, 40), rng.randint(100, 9999) / 100
            rows.append([item, str(q), f"{price:.2f}", f"{q * price:.2f}"])
        blocks = [{"kind": "heading", "text": f"Section {n + 1}: {site} store review"}]
        if n == 0:
            blocks.append({"kind": "text", "text": f"Report {fields['report_id']} covers {fields['site']}. "
                           f"The inspector was {fields['inspector']} on {fields['inspection_date']}."})
        blocks += [
            {"kind": "text", "text": f"{person} counted the stock twice. The second count was {rng.randint(1, 9)}.{rng.randint(0, 9)}% "
             f"lower than the ledger, so {rng.choice(ITEMS).lower()} orders are on hold until week {rng.randint(2, 50)}."},
            {"kind": "table", "text": "", "table": rows},
            {"kind": "text", "text": f"Next visit: {rng.choice(PEOPLE)} will check bay {rng.randint(1, 60)} at {site}. "
             f"The limit for that bay is {rng.randint(200, 900)} kg."}]
        out.append(blocks)
    return out, fields


def place(sections, locate):
    return [{**b, "locator": locate(n, i, b)} for n, s in enumerate(sections) for i, b in enumerate(s)]


def draw_pdf(path: Path, sections, columns: int = 1) -> list[dict]:
    width, height = A4
    margin, gap = 56, 20
    col_w = (width - 2 * margin - gap * (columns - 1)) / columns
    canvas = Canvas(str(path), pagesize=A4, invariant=1)
    gold = []
    for page in range(0, len(sections), columns):
        for col, blocks in enumerate(sections[page:page + columns]):
            x, y = margin + col * (col_w + gap), height - margin
            for b in blocks:
                if b["kind"] == "table":
                    item = Table(b["table"], colWidths=[col_w / 4] * 4)
                    item.setStyle([("GRID", (0, 0), (-1, -1), .5, colors.black), ("FONTSIZE", (0, 0), (-1, -1), 8)])
                else:
                    item = Paragraph(b["text"], STYLES["Heading2" if b["kind"] == "heading" else "BodyText"])
                w, h = item.wrapOn(canvas, col_w, height)
                y -= h
                assert y > margin, "page overflow"
                item.drawOn(canvas, x, y)
                box = {"left": x, "top": height - y - h, "right": x + w, "bottom": height - y}
                gold.append({**b, "locator": {"kind": "page", "page": page // columns + 1,
                                              "bbox": {k: round(v, 1) for k, v in box.items()}}})
                y -= 10
        canvas.showPage()
    canvas.save()
    return gold


def draw_docx(path: Path, sections) -> list[dict]:
    doc = Docx()
    for blocks in sections:
        for b in blocks:
            if b["kind"] == "table":
                t = doc.add_table(len(b["table"]), 4, style="Table Grid")
                for r, row in enumerate(b["table"]):
                    for c, v in enumerate(row):
                        t.cell(r, c).text = v
            elif b["kind"] == "heading":
                doc.add_heading(b["text"], 1)
            else:
                doc.add_paragraph(b["text"])
    doc.save(path)
    size = len(sections[0]), len(sections[-1])
    # Index counts body elements in order, tables included.
    return place(sections, lambda n, i, b: {"kind": "paragraph", "index": i if n == 0 else size[0] + (n - 1) * size[1] + i})


def draw_xlsx(path: Path, sections) -> list[dict]:
    book = Workbook()
    book.remove(book.active)
    gold = []
    for n, blocks in enumerate(sections):
        sheet = book.create_sheet(f"Section {n + 1}")
        row = 1
        for b in blocks:
            rows = b.get("table") or [[b["text"]]]
            for r, values in enumerate(rows):
                for c, v in enumerate(values):
                    sheet.cell(row + r, c + 1, v)
            end = row + len(rows) - 1
            cells = f"A{row}:D{end}" if b["kind"] == "table" else f"A{row}"
            gold.append({**b, "locator": {"kind": "cell", "sheet": sheet.title, "cells": cells}})
            row = end + 2
    book.save(path)
    return gold


def draw_pptx(path: Path, sections) -> list[dict]:
    deck = Presentation()
    for blocks in sections:
        slide = deck.slides.add_slide(deck.slide_layouts[5])
        slide.shapes.title.text = blocks[0]["text"]
        top = 1.5
        for b in blocks[1:]:
            if b["kind"] == "table":
                t = slide.shapes.add_table(len(b["table"]), 4, Inches(.5), Inches(top), Inches(9), Inches(2)).table
                for r, row in enumerate(b["table"]):
                    for c, v in enumerate(row):
                        t.cell(r, c).text = v
                top += 3
            else:
                box = slide.shapes.add_textbox(Inches(.5), Inches(top), Inches(9), Inches(.8)).text_frame
                box.word_wrap, box.text = True, b["text"]
                top += .9
    deck.save(path)
    return place(sections, lambda n, i, b: {"kind": "slide", "slide": n + 1})


def degrade(source: Path, target: Path, level: int, rng: random.Random) -> None:
    """Turn a clean PDF into an image-only scan. Level 1 is mild, 3 is a poor phone photo."""
    pages = []
    for page in pypdfium2.PdfDocument(source):
        im = page.render(scale=(200, 150, 120)[level - 1] / 72).to_pil().convert("L")
        im = im.rotate(rng.uniform(.3, .8) * level * rng.choice((-1, 1)), expand=True, fillcolor=255, resample=Image.BICUBIC)
        im = im.filter(ImageFilter.GaussianBlur(.35 * level))
        im = ImageEnhance.Contrast(im).enhance(1 - .15 * level)
        noise = Image.frombytes("L", im.size, rng.randbytes(im.width * im.height)).point(lambda v: v * 12 * level // 255)
        pages.append(ImageChops.subtract(im, noise).convert("RGB"))
    if target.suffix == ".pdf":
        pages[0].save(target, save_all=True, append_images=pages[1:], resolution=(200, 150, 120)[level - 1], quality=90 - 20 * level)
    else:
        assert len(pages) == 1
        pages[0].save(target, quality=90 - 20 * level)


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    plan = [("pdf", 1), ("pdf", 2), ("pdf", 4), ("pdf2col", 2), ("pdf2col", 4), ("docx", 1), ("docx", 2), ("docx", 3), ("docx", 5),
            ("xlsx", 1), ("xlsx", 2), ("xlsx", 4), ("pptx", 1), ("pptx", 2), ("pptx", 4),
            ("scan1", 1), ("scan1", 2), ("scan2", 2), ("scan3", 1), ("photo3", 1)]
    records = []
    for n, (kind, size) in enumerate(plan):
        rng = random.Random(f"{SEED}:{n}")
        sections, fields = content(rng, size)
        scan = kind.startswith(("scan", "photo"))
        ext = "pdf" if kind.startswith(("pdf", "scan")) else "jpg" if scan else kind
        path = OUT / f"syn-{n + 1:02d}-{kind}.{ext}"
        if scan:
            clean = path.with_suffix(".clean.tmp.pdf")
            blocks = draw_pdf(clean, sections)
            degrade(clean, path, int(kind[-1]), rng)
            clean.unlink()
            for b in blocks:  # Rotation moves the text, so the clean boxes no longer apply.
                b["locator"]["bbox"] = None
        elif ext == "pdf":
            blocks = draw_pdf(path, sections, 2 if kind == "pdf2col" else 1)
        else:
            blocks = {"docx": draw_docx, "xlsx": draw_xlsx, "pptx": draw_pptx}[kind](path, sections)
        records.append({"file": path.name, "kind": kind, "origin": "synthetic", "split": ("dev", "test")[n % 2],
                        "fields": fields, "blocks": blocks})
    GOLD.write_text(json.dumps(records, indent=1) + "\n", encoding="utf-8", newline="\n")
    print(f"{len(records)} documents, {sum(len(r['blocks']) for r in records)} gold blocks")


if __name__ == "__main__":
    main()
