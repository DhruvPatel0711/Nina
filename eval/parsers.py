"""Which parser reads a picture of a page best? Docling in the app against PaddleOCR-VL and MinerU, on the same pictures.

python -m eval.parsers docling     on this computer: the app's own reading of each picture
python -m eval.parsers dev|test    scores; the two others come from the cloud (eval/pages_cloud.py). Test is scored once.

30 real pages of OmniDocBench and the synthetic scans and photo of eval/gold. The rules are in docs/DECISIONS.md.
"""
import json
import re
import statistics
import sys
import time
import unicodedata
from collections import Counter
from html.parser import HTMLParser
from pathlib import Path

from eval.runs import ROOT, gain, interval, save

LOOK, RESULTS = ROOT / "data/eval/look/pages", ROOT / "eval/results/stage6"
OMNI = ROOT / "data/raw/omnidocbench/revision_aa1ee96d106d"
PARSERS = ("docling", "paddle", "mineru")
TEXT = {"title", "text_block", "list_group", "reference", "figure_caption", "figure_footnote", "table_caption", "table_footnote", "page_footnote", "code_txt", "code_txt_caption"}
RUN = 3  # Letters. Runs of letters also fit Chinese, which has no spaces between words.
SCAN_DPI = 150
KINDS = {"PPT2PDF": "slides", "colorful_textbook": "textbook", "academic_literature": "academic paper"}


def plain(text: str) -> str:
    """Letters and digits only. Parsers differ in spaces, line breaks and how they write a formula inside a sentence."""
    text = re.sub(r"\\[a-zA-Z]+|<[^>]+>", " ", text)
    return re.sub(r"[\W_]+", "", unicodedata.normalize("NFKC", text)).lower()


def runs(texts: list[str]) -> Counter:
    """Counted in each text apart, so the order of the texts does not matter."""
    return Counter(t[i:i + RUN] for t in map(plain, texts) for i in range(max(1, len(t) - RUN + 1)) if t)


def f1(right: float, wanted: float, given: float) -> float:
    return 2 * right / (wanted + given) if wanted + given else 1.0


class Grid(HTMLParser):
    """An HTML table as rows of cells. A merged cell stands in every place it covers."""

    def __init__(self):
        super().__init__()
        self.at, self.cells, self.row, self.col = None, {}, -1, 0

    def handle_starttag(self, tag, attrs):
        if tag == "tr":
            self.row, self.col = self.row + 1, 0
        elif tag in ("td", "th"):
            a = dict(attrs)
            high, wide = (int(a[k]) if (a.get(k) or "").isdigit() else 1 for k in ("rowspan", "colspan"))
            while (self.row, self.col) in self.cells:
                self.col += 1
            self.at = [(self.row + r, self.col + c) for r in range(min(high, 200)) for c in range(min(wide, 200))]
            self.cells |= dict.fromkeys(self.at, "")

    def handle_data(self, data):
        for place in self.at or ():
            self.cells[place] += data

    def handle_endtag(self, tag):
        if tag in ("td", "th"):
            self.at = None


def grid(html: str) -> dict[tuple[int, int], str]:
    parser = Grid()
    parser.feed(html)
    return parser.cells


def neighbours(cells: dict[tuple[int, int], str]) -> Counter:
    """The measure of the ICDAR 2013 table contest: which text stands beside or below which. It needs no matching of rows."""
    text = {k: p for k, v in cells.items() if (p := plain(v))}
    return Counter((text[r, c], text[to], to[0] > r) for r, c in text for to in ((r, c + 1), (r + 1, c)) if to in text and text[to] != text[r, c])


def score(gold: dict, got: dict) -> dict[str, float]:
    """gold and got: {"text": [...], "tables": [cells, ...]}; gold also has "other", text that a parser may give and need not."""
    want, have = runs(gold["text"]), runs(got["text"])
    out = {}
    if want:
        # Text that stands in a table, a formula or a page header is not wrong. It counts neither for nor against.
        extra = have - want - runs(gold["other"] + [v for t in gold["tables"] for v in t.values()])
        right = (want & have).total()
        out["text"] = f1(right, want.total(), right + extra.total())
    if gold["tables"]:
        want, have = (sum((neighbours(t) for t in side["tables"]), Counter()) for side in (gold, got))
        out["tables"] = f1((want & have).total(), want.total(), have.total())
    return {k: round(v, 4) for k, v in out.items()}


def table(rows: list[list[str]]) -> dict[tuple[int, int], str]:
    return {(r, c): v for r, row in enumerate(rows) for c, v in enumerate(row)}


def given(blocks: list[list[str]]) -> dict:
    """What the two cloud parsers returned: [kind, content] for each part of the page, tables as HTML."""
    out = {"text": [], "tables": []}
    for kind, content in blocks:
        if "<table" in content or "<td" in content:
            out["tables"].append(grid(content))
        elif kind not in ("equation", "equation_block", "display_formula", "formula_number", "header", "footer", "page_number", "number", "header_image", "footer_image", "image", "image_block", "chart"):
            out["text"].append(content)
    return out


def ours(blocks) -> dict:
    return {"text": [b.text for b in blocks if not b.table and b.kind != "formula"], "tables": [table(b.table) for b in blocks if b.table]}


def scans() -> list[dict]:
    """The pages of the synthetic scans and the photo, each with what stands on it."""
    out = []
    for r in json.loads((ROOT / "eval/gold/documents.json").read_text(encoding="utf-8")):
        if r["kind"].startswith(("scan", "photo")):
            for n in sorted({b["locator"]["page"] for b in r["blocks"]}):
                here = [b for b in r["blocks"] if b["locator"]["page"] == n]
                out.append({"key": f"{Path(r['file']).stem}-p{n}.png", "file": r["file"], "page": n, "split": r["split"], "type": "synthetic photo" if r["kind"].startswith("photo") else "synthetic scan", "english": True,
                            "gold": {"text": [b["text"] for b in here if b["kind"] != "table"], "tables": [table(b["table"]) for b in here if b["kind"] == "table"], "other": []}})
    return out


def real() -> list[dict]:
    split = {p["page_id"]: p["split"] for p in json.loads((ROOT / "data/selected/omnidocbench/manifest.json").read_text(encoding="utf-8"))["pages"]}
    out = []
    for page in json.loads((OMNI / "OmniDocBench.json").read_text(encoding="utf-8")):
        info = page["page_info"]
        if info["image_path"] in split:
            parts = [d for d in page["layout_dets"] if not d.get("ignore")]
            what = info["page_attribute"]
            out.append({"key": info["image_path"], "split": split[info["image_path"]], "type": KINDS.get(what["data_source"], what["data_source"].replace("_", " ")), "english": what["language"] == "english",
                        "gold": {"text": [d.get("text") or "" for d in parts if d["category_type"] in TEXT], "tables": [grid(d["html"]) for d in parts if d["category_type"] == "table"],
                                 "other": [d.get("text") or d.get("latex") or "" for d in page["layout_dets"] if d["category_type"] not in TEXT | {"table"} or d.get("ignore")]}})
    return out


def picture(page: dict) -> bytes:
    """The picture that every parser gets. A page of a scanned PDF is drawn once, here."""
    if "file" not in page:
        return (OMNI / "images" / page["key"]).read_bytes()
    import io

    import pypdfium2
    from PIL import Image
    path = ROOT / "data/synthetic" / page["file"]
    image = Image.open(path) if path.suffix == ".jpg" else pypdfium2.PdfDocument(path)[page["page"] - 1].render(scale=SCAN_DPI / 72).to_pil()
    out = io.BytesIO()
    image.convert("RGB").save(out, "PNG")
    return out.getvalue()


def docling() -> None:
    """The app's own reading, on this computer. Pages already read are kept."""
    from datetime import UTC, datetime

    from engine.core.contracts import Access, Document
    from engine.docs.kinds import media_type
    from engine.docs.parse import parse
    out = LOOK / "docling.jsonl"
    done = {json.loads(line)["key"] for line in out.read_text(encoding="utf-8").splitlines()} if out.exists() else set()
    LOOK.mkdir(parents=True, exist_ok=True)
    with out.open("a", encoding="utf-8") as f:
        for page in [*scans(), *real()]:
            if page["key"] in done:
                continue
            path = LOOK / "page.bin"
            path.write_bytes(picture(page))
            doc = Document(doc_id="page", version="page", filename=page["key"], media_type=media_type(path.read_bytes()), ingested_at=datetime.now(UTC), access=Access(owner_id="local", data_class="public"))
            start, line = time.perf_counter(), {}
            try:
                line = {"text": (o := ours(parse(doc, path).blocks))["text"], "tables": [[[*k, v] for k, v in t.items()] for t in o["tables"]]}
            except Exception as ex:
                line = {"error": f"{type(ex).__name__}: {ex}"[:300]}
            f.write(json.dumps({"key": page["key"], "seconds": round(time.perf_counter() - start, 2), **line}, ensure_ascii=False) + "\n")
            f.flush()
            print(page["key"], line.get("error", "ok"), flush=True)


def read(parser: str) -> dict[str, dict]:
    out = {}
    for line in map(json.loads, (LOOK / f"{parser}.jsonl").read_text(encoding="utf-8").splitlines()):
        got = {"text": [], "tables": []} if "error" in line else given(line["blocks"]) if "blocks" in line else {"text": line["text"], "tables": [{(r, c): v for r, c, v in t} for t in line["tables"]]}
        out[line["key"]] = {**got, "seconds": line["seconds"], "error": line.get("error")}
    return out


def judge(pages: list[dict], got: dict[str, dict[str, dict]]) -> dict:
    """Every parser on every page, by type, and each cloud parser against Docling on the same pages."""
    marks = {p: {g["key"]: score(g["gold"], r[g["key"]]) for g in pages} for p, r in got.items()}
    # Control: each page is scored against the reading of another page.
    turned = {g["key"]: score(g["gold"], got["docling"][o["key"]]) for g, o in zip(pages, pages[1:] + pages[:1])}
    alone = {g["key"]: g["key"] for g in pages}
    types, by_type, against = {g["key"]: g["type"] for g in pages}, {}, {}
    groups = {"all pages": list(types), "every English page": [g["key"] for g in pages if g["english"]], "real pages, Chinese or mixed": [g["key"] for g in pages if not g["english"]]}
    groups |= {t: [k for k in types if types[k] == t] for t in dict.fromkeys(types.values())}
    for kind, keys in groups.items():
        for what in ("text", "tables"):
            here = [k for k in keys if what in marks["docling"][k]]
            if here:
                by_type.setdefault(kind, {})[what] = {"pages": len(here), **{p: round(statistics.mean(m[k][what] for k in here), 3) for p, m in marks.items()}}
                for p in got.keys() - {"docling"}:
                    against.setdefault(kind, {}).setdefault(p, {})[what] = gain({k: marks[p][k][what] for k in here}, {k: marks["docling"][k][what] for k in here}, alone)
    return {"by_type": by_type, "against_docling": against, "control_another_page": {w: round(statistics.mean(m[w] for m in turned.values() if w in m), 3) for w in ("text", "tables") if any(w in m for m in turned.values())},
            "seconds": {p: round(statistics.median(r[g["key"]]["seconds"] for g in pages), 1) for p, r in got.items()},
            "not_read": {p: [g["key"] for g in pages if r[g["key"]]["error"]] for p, r in got.items()},
            "text": {p: interval([(k, v["text"]) for k, v in m.items() if "text" in v]) for p, m in marks.items()}, "scores": {k: {p: m[k] for p, m in marks.items()} for k in types}}


def main(what: str) -> None:
    if what == "docling":
        return docling()
    if what == "test" and (RESULTS / "parsers-test.json").exists():
        sys.exit("the test pages were scored already")
    result = judge([p for p in [*scans(), *real()] if p["split"] == what], {p: read(p) for p in PARSERS})
    print(save(f"parsers-{what}", {"split": what, "measure": "F1 of runs of three letters; F1 of neighbouring cells", **result}, RESULTS))
    print(json.dumps({k: v for k, v in result.items() if k != "scores"}, indent=1))


if __name__ == "__main__":
    main(sys.argv[1])
