"""Answers for a person to mark: python -m eval.marking make NAME [NAME ...] | save MARKS.json WHO

make writes data/eval/marking/form.html, which git ignores because it holds benchmark text. The form hides which model
wrote an answer. save puts only question IDs, models and marks in eval/results/stage3/marks.json.
"""
import html
import json
import random
import re
import sys
from pathlib import Path

from eval.corpus import WORK
from eval.runs import SEED, save

FOLDER, COUNT = WORK / "marking", 50
MARKS = ("supported", "unsupported", "unsure")

MATH = re.compile(r"\$\$(.+?)\$\$|\$([^$]+?)\$|\\\((.+?)\\\)", re.S)

PAGE = """<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Mark the answers</title><style>
:root{color-scheme:light dark}body{max-width:46rem;margin:0 auto;padding:1rem 1rem 6rem;font:1rem/1.55 system-ui}
article{margin:2.5rem 0;padding-top:1.5rem;border-top:1px solid #8886}h2{font-size:1.15rem}h2 p{display:inline}.answer{font-size:1.1rem}
details{margin:.5rem 0}summary{cursor:pointer;padding:.4rem 0}.passage{padding:.25rem 1rem;border-left:3px solid #8886;overflow-x:auto}.passage p{margin:.6rem 0;overflow-wrap:anywhere}
math{font-size:1.08em}math[display=block]{margin:.8rem 0}table{border-collapse:collapse;margin:.8rem 0}td{border:1px solid #8886;padding:.3rem .6rem}code{font-size:.9em}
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


def _formula(m: re.Match) -> str:
    """MathML, which browsers draw themselves. A formula that cannot be converted stays as its source."""
    source = next(g for g in m.groups() if g)
    try:
        from latex2mathml.converter import convert  # Comes with Docling.
        return convert(source.strip(), display="block" if m[1] else "inline")
    except Exception:
        return f"<code>{html.escape(source)}</code>"


def readable(text: str) -> str:
    """Safe HTML with drawn formulas and tables. Nothing is left out or reworded, because this text is what gets judged."""
    drawn = []

    def keep(m):
        drawn.append(_formula(m))
        return f"\0{len(drawn) - 1}\0"
    out, rows = [], []
    for line in [*html.escape(MATH.sub(keep, text), quote=False).split("\n"), ""]:
        if " | " in line:
            rows.append("<tr>" + "".join(f"<td>{c.strip()}</td>" for c in line.split(" | ")) + "</tr>")
            continue
        if rows:
            out.append(f"<table>{''.join(rows)}</table>")
            rows = []
        if line.strip():
            out.append(f"<p>{line}</p>")
    return re.sub("\0(\\d+)\0", lambda m: drawn[int(m[1])], "".join(out))


def form(items: list[tuple[str, str]], answers: dict[str, dict]) -> str:
    parts = []
    for n, (model, q) in enumerate(items, 1):
        t = answers[model][q]
        passages = "".join(f"<details{' open' if len(t['cited']) == 1 else ''}><summary>Cited passage {i}</summary><div class=passage>{readable(t['passages'][c - 1])}</div></details>"
                           for i, c in enumerate(t["cited"], 1))
        choices = "".join(f'<label><input type="radio" name="a{n}" value="{m}">{m.capitalize()}</label>' for m in MARKS)
        parts.append(f'<article id="a{n}"><h2>{n}. {readable(t["question"])}</h2><div class="answer">{readable(t["answer"])}</div>{passages}'
                     f'<fieldset><legend>Do the passages support it?</legend>{choices}</fieldset></article>')
    return PAGE.replace("<!--KEY-->", f"nina-marks-{SEED}-{len(items)}").replace("<!--ITEMS-->", "\n".join(parts))


def main() -> int:
    do, *names = sys.argv[1:]
    if do == "make":
        answers = {n: json.loads((WORK / "answers" / f"{n}.json").read_text(encoding="utf-8")) for n in names}
        FOLDER.mkdir(exist_ok=True)
        key = FOLDER / "key.json"  # Once chosen, the answers stay, or marks already given would belong to others.
        items = json.loads(key.read_text(encoding="utf-8")) if key.exists() else choose(answers)
        (FOLDER / "form.html").write_text(form(items, answers), encoding="utf-8")
        key.write_text(json.dumps(items), encoding="utf-8")
        print(len(items), "answers in", FOLDER / "form.html")
        return 0
    if len(names) != 2:
        sys.exit("Say who marked them: save MARKS.json WHO")
    marks = json.loads(Path(names[0]).read_text(encoding="utf-8"))
    items = json.loads((FOLDER / "key.json").read_text(encoding="utf-8"))
    rows = [{"question": q, "model": m, "mark": marks[f"a{n}"]} for n, (m, q) in enumerate(items, 1) if marks.get(f"a{n}") in MARKS]
    print(save("marks", {"marked_by": names[1], "asked": len(items), "marks": rows}), len(rows), "marks")
    return 0


if __name__ == "__main__":
    sys.exit(main())
