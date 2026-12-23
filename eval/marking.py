"""Answers for a person to mark: python -m eval.marking make NAME [NAME ...] | save MARKS.json

make writes data/eval/marking/form.html, which git ignores because it holds benchmark text. The form hides which model
wrote an answer. save puts only question IDs, models and marks in eval/results/stage3/marks.json.
"""
import html
import json
import random
import sys
from pathlib import Path

from eval.corpus import WORK
from eval.runs import SEED, save

FOLDER, COUNT = WORK / "marking", 50
MARKS = ("supported", "unsupported", "unsure")

PAGE = """<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Mark the answers</title><style>
:root{color-scheme:light dark}body{max-width:46rem;margin:0 auto;padding:1rem 1rem 6rem;font:1rem/1.55 system-ui}
article{margin:2.5rem 0;padding-top:1.5rem;border-top:1px solid #8886}h2{font-size:1.15rem}.answer{font-size:1.1rem}
details{margin:.5rem 0}summary{cursor:pointer;padding:.4rem 0}pre{white-space:pre-wrap;overflow-wrap:anywhere;font:inherit;opacity:.85}
fieldset{border:0;padding:0;display:flex;flex-wrap:wrap;gap:.5rem 1.5rem}label{min-height:2.75rem;display:flex;align-items:center;gap:.5rem;cursor:pointer}
input{width:1.2rem;height:1.2rem}footer{position:fixed;inset:auto 0 0;padding:.75rem 1rem;background:Canvas;border-top:1px solid #8886;display:flex;gap:1rem;align-items:center;justify-content:center}
button{font:inherit;padding:.6rem 1.2rem}</style>
<h1>Mark the answers</h1>
<p>Read the answer, then the passages it cites. <b>Supported</b>: every claim in the answer is in those passages. <b>Unsupported</b>: at least one claim
is missing from them or contradicted. Judge only what the passages say, not what you know. Your marks stay in this browser until you press Download.</p>
<!--ITEMS-->
<footer><span id="n"></span><button id="save">Download marks</button></footer>
<script>
const KEY = '<!--KEY-->', marks = JSON.parse(localStorage.getItem(KEY) || '{}'), all = document.querySelectorAll('article')
const show = () => { document.getElementById('n').textContent = Object.keys(marks).length + ' of ' + all.length + ' marked' }
for (const a of all) for (const i of a.querySelectorAll('input')) {
  i.checked = marks[a.id] === i.value
  i.onchange = () => { marks[a.id] = i.value; localStorage.setItem(KEY, JSON.stringify(marks)); show() }
}
document.getElementById('save').onclick = () => {
  const a = document.createElement('a')
  a.href = URL.createObjectURL(new Blob([JSON.stringify(marks, null, 1)], { type: 'application/json' })); a.download = 'nina-marks.json'; a.click()
}
show()
</script></html>"""


def choose(answers: dict[str, dict], count: int = COUNT) -> list[tuple[str, str]]:
    """(model, question ID), the models by turns so each gets an equal share, then shuffled. Refusals have nothing to mark."""
    rng, left = random.Random(SEED), {}
    for model, texts in answers.items():
        left[model] = sorted(q for q, t in texts.items() if t["answer"].strip() and t["cited"])
        rng.shuffle(left[model])
    out = []
    while len(out) < count and any(left.values()):
        out += [(m, left[m].pop()) for m in left if left[m]]
    out = out[:count]
    rng.shuffle(out)
    return out


def form(items: list[tuple[str, str]], answers: dict[str, dict]) -> str:
    parts = []
    for n, (model, q) in enumerate(items, 1):
        t = answers[model][q]
        passages = "".join(f"<details{' open' if len(t['cited']) == 1 else ''}><summary>Cited passage {i}</summary><pre>{html.escape(t['passages'][c - 1])}</pre></details>"
                           for i, c in enumerate(t["cited"], 1))
        choices = "".join(f'<label><input type="radio" name="a{n}" value="{m}">{m.capitalize()}</label>' for m in MARKS)
        parts.append(f'<article id="a{n}"><h2>{n}. {html.escape(t["question"])}</h2><p class="answer">{html.escape(t["answer"])}</p>{passages}'
                     f'<fieldset><legend>Do the passages support it?</legend>{choices}</fieldset></article>')
    return PAGE.replace("<!--KEY-->", f"nina-marks-{SEED}-{len(items)}").replace("<!--ITEMS-->", "\n".join(parts))


def main() -> int:
    do, *names = sys.argv[1:]
    if do == "make":
        answers = {n: json.loads((WORK / "answers" / f"{n}.json").read_text(encoding="utf-8")) for n in names}
        items = choose(answers)
        FOLDER.mkdir(exist_ok=True)
        (FOLDER / "form.html").write_text(form(items, answers), encoding="utf-8")
        (FOLDER / "key.json").write_text(json.dumps(items), encoding="utf-8")
        print(len(items), "answers in", FOLDER / "form.html")
        return 0
    marks = json.loads(Path(names[0]).read_text(encoding="utf-8"))
    items = json.loads((FOLDER / "key.json").read_text(encoding="utf-8"))
    rows = [{"question": q, "model": m, "mark": marks[f"a{n}"]} for n, (m, q) in enumerate(items, 1) if marks.get(f"a{n}") in MARKS]
    print(save("marks", {"marked_by": "a person", "asked": len(items), "marks": rows}), len(rows), "marks")
    return 0


if __name__ == "__main__":
    sys.exit(main())
