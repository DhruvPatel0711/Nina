"""Phase 0 trial: can Docling parse every target format on the laptop CPU, with usable locators?

Scores against eval/gold/documents.json. Only the dev half is scored: the test half stays unseen until a gate.
"""
import json
import os
import random
import re
import statistics
import sys
import tempfile
import time
from collections import Counter
from importlib.metadata import version
from pathlib import Path

ROOT = Path(__file__).parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
os.environ.setdefault("HF_HOME", str(ROOT / "data/.cache/huggingface"))

from build_synthetic_docs import degrade  # noqa: E402
from docling.datamodel.accelerator_options import AcceleratorOptions  # noqa: E402
from docling.datamodel.base_models import InputFormat  # noqa: E402
from docling.datamodel.pipeline_options import PdfPipelineOptions, RapidOcrOptions  # noqa: E402
from docling.document_converter import DocumentConverter, ImageFormatOption, PdfFormatOption  # noqa: E402

RESULT = ROOT / "eval/results/phase0_docling_cpu.json"


def words(text: str) -> Counter:
    return Counter(re.findall(r"[\w.%/-]*\w", text.lower()))


def overlap(gold: Counter, got: Counter) -> float:
    return sum((gold & got).values()) / max(1, sum(gold.values()))


def score(record: dict, doc) -> dict:
    blocks = record["blocks"]
    grids = [[[c.text.strip() for c in row] for row in t.data.grid] for t in doc.tables]
    prose = " ".join(b["text"] for b in blocks if b["kind"] != "table")
    body = " ".join(t.text for t in doc.texts)
    cells = [(n, r, c, v) for n, b in enumerate(b for b in blocks if b["kind"] == "table")
             for r, row in enumerate(b["table"]) for c, v in enumerate(row)]
    # Spreadsheets have no headings or paragraphs, so Docling returns text cells as one-cell tables.
    singles = [g[0][0] for g in grids if len(g) == 1 and len(g[0]) == 1]
    grids = [g for g in grids if len(g) > 1]
    right = sum(n < len(grids) and r < len(grids[n]) and c < len(grids[n][r]) and grids[n][r][c] == v for n, r, c, v in cells)
    everything = f"{body} {' '.join(singles)}"
    items = [*doc.texts, *doc.tables]
    return {"word_recall": round(overlap(words(prose), words(everything)), 3),
            "table_cell_accuracy": round(right / len(cells), 3),
            "key_fields_found": f"{sum(v in everything for v in record['fields'].values())}/{len(record['fields'])}",
            "items_with_page": round(sum(bool(i.prov) for i in items) / max(1, len(items)), 2),
            "items_with_box": round(sum(bool(i.prov and i.prov[0].bbox and i.prov[0].bbox.area() > 0) for i in items) / max(1, len(items)), 2)}


def box_overlap(record: dict, doc) -> float | None:
    """How much of Docling's box lies inside the gold box for the same text; the median over matched blocks."""
    shares = []
    found = [(t.text, t.prov[0]) for t in doc.texts if t.prov]
    for b in record["blocks"]:
        g = b["locator"].get("bbox")
        match = next((p for text, p in found if g and text.strip() == b["text"]), None)
        if match:
            d = match.bbox.to_top_left_origin(doc.pages[match.page_no].size.height)
            w = max(0, min(d.r, g["right"]) - max(d.l, g["left"]))
            h = max(0, min(d.b, g["bottom"]) - max(d.t, g["top"]))
            # Gold boxes span the whole column, so Docling's tighter box should sit inside them.
            same_page = match.page_no == b["locator"]["page"]
            shares.append(same_page * min(1, h / (d.b - d.t)) * min(1, w / (d.r - d.l)))
    return round(statistics.median(shares), 2) if shares else None


def dev_photo(record: dict, folder: Path) -> dict:
    """The gold set's only photo is in test, so make a separate one from a dev PDF."""
    name = "dev-photo.jpg"
    degrade(ROOT / "data/synthetic" / record["file"], folder / name, 3, random.Random(1))
    return {**record, "file": name, "kind": "photo3 (made from syn-01)",
            "blocks": [{**b, "locator": {**b["locator"], "bbox": None}} for b in record["blocks"]]}


def main():
    # ONNX, because RapidOCR's PyTorch weights are old pickle files that torch rightly refuses to load.
    options = PdfPipelineOptions(accelerator_options=AcceleratorOptions(device="cpu", num_threads=8), do_ocr=True,
                                 ocr_options=RapidOcrOptions(backend="onnxruntime"))
    converter = DocumentConverter(format_options={InputFormat.PDF: PdfFormatOption(pipeline_options=options),
                                                  InputFormat.IMAGE: ImageFormatOption(pipeline_options=options)})
    gold = [r for r in json.loads((ROOT / "eval/gold/documents.json").read_text(encoding="utf-8")) if r["split"] == "dev"]
    photo_dir = Path(tempfile.mkdtemp())
    gold.append(dev_photo(gold[0], photo_dir))
    converter.convert(ROOT / "data/synthetic" / next(r["file"] for r in gold if r["kind"] == "pdf"))  # Load models first.
    out = {"docling": version("docling"), "ocr": "rapidocr, onnxruntime", "device": "cpu", "threads": 8, "split": "dev", "files": []}
    for r in gold:
        t = time.perf_counter()
        try:
            path = ROOT / "data/synthetic" / r["file"]
            doc = converter.convert(path if path.exists() else photo_dir / r["file"]).document
            res = {"seconds": round(time.perf_counter() - t, 1), **score(r, doc), "box_agreement": box_overlap(r, doc)}
        except Exception as ex:  # A failed format is a result, not a crash.
            res = {"error": type(ex).__name__}
        out["files"].append({"file": r["file"], "kind": r["kind"], "sections": len({b["text"] for b in r["blocks"] if b["kind"] == "heading"}), **res})
        print(json.dumps(out["files"][-1]), flush=True)
    RESULT.write_text(json.dumps(out, indent=1) + "\n", encoding="utf-8", newline="\n")


if __name__ == "__main__":
    main()
