"""Phase 0 trial: can Docling parse every target format on the laptop CPU, with usable locators?

Scores against eval/gold/documents.json. Only the dev half is scored: the test half stays unseen until a gate.
"""
import json
import os
import re
import time
from collections import Counter
from importlib.metadata import version
from pathlib import Path

ROOT = Path(__file__).parents[2]
os.environ.setdefault("HF_HOME", str(ROOT / "data/.cache/huggingface"))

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


def main():
    # ONNX, because RapidOCR's PyTorch weights are old pickle files that torch rightly refuses to load.
    options = PdfPipelineOptions(accelerator_options=AcceleratorOptions(device="cpu", num_threads=8), do_ocr=True,
                                 ocr_options=RapidOcrOptions(backend="onnxruntime"))
    converter = DocumentConverter(format_options={InputFormat.PDF: PdfFormatOption(pipeline_options=options),
                                                  InputFormat.IMAGE: ImageFormatOption(pipeline_options=options)})
    gold = [r for r in json.loads((ROOT / "eval/gold/documents.json").read_text(encoding="utf-8")) if r["split"] == "dev"]
    converter.convert(ROOT / "data/synthetic" / next(r["file"] for r in gold if r["kind"] == "pdf"))  # Load models first.
    out = {"docling": version("docling"), "ocr": "rapidocr, onnxruntime", "device": "cpu", "threads": 8, "split": "dev", "files": []}
    for r in gold:
        t = time.perf_counter()
        try:
            res = {"seconds": None, **score(r, converter.convert(ROOT / "data/synthetic" / r["file"]).document)}
            res["seconds"] = round(time.perf_counter() - t, 1)
        except Exception as ex:  # A failed format is a result, not a crash.
            res = {"error": type(ex).__name__}
        out["files"].append({"file": r["file"], "kind": r["kind"], "sections": len({b["text"] for b in r["blocks"] if b["kind"] == "heading"}), **res})
        print(json.dumps(out["files"][-1]), flush=True)
    RESULT.write_text(json.dumps(out, indent=1) + "\n", encoding="utf-8", newline="\n")


if __name__ == "__main__":
    main()
