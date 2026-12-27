"""The cloud part of stage 6: two parsers read page pictures, and a model compares questions with pictures of pages.

python scripts/build_kaggle.py pages    on this computer: packs pictures, papers and questions, without any right answer
python -m eval.pages_cloud paddle|mineru|images [N]    on a cloud GPU; with N only the first N pieces, as a trial
python -m eval.parsers dev|test, python -m eval.page_images judge    then on this computer, with the results in data/eval/look/pages

It needs nothing of Nina's engine. Each part writes one line for each page or paper, so a run that stops can go on.
"""
import json
import sys
import time
from pathlib import Path

HOME = Path(__file__).parents[1]
CLOUD = HOME / "data/eval/pages"  # package.json, pages/ and papers/ go in; one file of results for each part comes out.
# The newest version of each on 2026-12-26, by commit, so that a later run reads the same weights. PaddleOCR picks its own (3.8.0: PaddleOCR-VL-1.8).
MINERU = ("opendatalab/MinerU2.5-Pro-2605-1.2B", "08aaea840498d49ce16247b6263196cf02814885")
IMAGES = ("ModernVBERT/colmodernvbert", "4c604428a6e1a7e33d0fb34837f0cdecbc22026e")
DPI = 100  # A page is about 850 by 1,100 pixels, and small print can still be read.
BATCH = 4


def each(name: str, items: list[str], work, limit: int | None) -> None:
    path = CLOUD / f"{name}.jsonl"
    before = map(json.loads, path.read_text(encoding="utf-8").splitlines()) if path.exists() else ()
    done = {line["key"] for line in before if "error" not in line}  # What failed is tried again, and the judge reads the last line of each.
    left = [i for i in items[:limit] if i not in done]
    print(f"{name}: {len(done)} done before, {len(left)} left", flush=True)
    start = time.time()
    with path.open("a", encoding="utf-8") as f:
        for n, item in enumerate(left, 1):
            began = time.time()
            try:
                line = work(item)
            except Exception as ex:  # A page that a parser cannot read is a result. The judge counts it as empty.
                line = {"error": f"{type(ex).__name__}: {ex}"[:300]}
            f.write(json.dumps({"key": item, "seconds": round(time.time() - began, 2), **line}, ensure_ascii=False) + "\n")
            f.flush()
            print(f"{name} {n}/{len(left)}, about {(time.time() - start) / n * (len(left) - n) / 60:.0f} more minutes", line.get("error", ""), flush=True)
    print(f"*** {name} done", flush=True)


def paddle():
    from paddleocr import PaddleOCRVL
    pipeline = PaddleOCRVL(pipeline_version="v1.8", engine="transformers")

    def work(page: str) -> dict:
        [result] = pipeline.predict(str(CLOUD / "pages" / page))
        got = result.json["res"]["parsing_res_list"]
        return {"blocks": [[b["block_label"], b["block_content"]] for b in got]}
    return work


def mineru():
    from mineru_vl_utils import MinerUClient
    from PIL import Image
    from transformers import AutoProcessor, Qwen2VLForConditionalGeneration
    name, revision = MINERU
    model = Qwen2VLForConditionalGeneration.from_pretrained(name, revision=revision, dtype="auto", device_map="auto")
    client = MinerUClient(backend="transformers", model=model, processor=AutoProcessor.from_pretrained(name, revision=revision, use_fast=True))

    def work(page: str) -> dict:
        got = client.two_step_extract(Image.open(CLOUD / "pages" / page).convert("RGB"))
        return {"blocks": [[b["type"], b["content"] or ""] for b in got]}
    return work


def images(questions: list[str]):
    import pypdfium2
    import torch
    from sentence_transformers import MultiVectorEncoder
    name, revision = IMAGES
    model = MultiVectorEncoder(name, revision=revision, device="cuda")
    asked = model.encode_query(questions)

    def work(paper: str) -> dict:
        pdf = pypdfium2.PdfDocument(CLOUD / "papers" / f"{paper}.pdf")
        scores = []
        for first in range(0, len(pdf), BATCH):
            pages = [pdf[n].render(scale=DPI / 72).to_pil().convert("RGB") for n in range(first, min(first + BATCH, len(pdf)))]
            with torch.inference_mode():
                scores.append(torch.as_tensor(model.similarity(asked, model.encode_document(pages))).float().cpu())
        table = torch.cat(scores, 1)
        if not torch.isfinite(table).all():
            raise ValueError("a score is not a number")
        return {"scores": [[round(v, 3) for v in row] for row in table.tolist()]}  # For each question, one number for each page.
    return work


def main(part: str, limit: int | None = None) -> None:
    sent = json.loads((CLOUD / "package.json").read_text(encoding="utf-8"))
    if part == "images":
        each(part, sent["papers"], images([q["query"] for q in sent["questions"]]), limit)
    else:
        each(part, sent["pages"], {"paddle": paddle, "mineru": mineru}[part](), limit)


if __name__ == "__main__":
    main(sys.argv[1], int(sys.argv[2]) if len(sys.argv) > 2 else None)
