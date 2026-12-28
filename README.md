# Nina

A local-first engine that reads documents, answers questions with citations, and remembers what matters.

**Status: stages 1 to 5b of 7 are done, and stage 6 is measured.** Nina now reads Word, Excel and PowerPoint files, scans and photos. Two stronger page readers were compared with the present one. Add papers in the browser and ask about them. Tell Nina a fact and she remembers it, with its date and what it replaced. A question gets an answer whose citations open the PDF with the words marked, or an honest refusal with the closest passages. Each answer can show how its passages were found. Delete a paper and a receipt shows what left each store. See the [plan](docs/PLAN.md).

## What was measured

One run on 173 public benchmark questions about 20 papers that were not used for any choice. Nina always searches all 110 papers and reads five passages.

| Search | Right section among the five | 95% interval |
|---|---|---|
| By meaning | 83.2% | 77.3 to 89.0 |
| By words (BM25) | 88.4% | 82.1 to 94.2 |
| Both, with `nomic-embed-text` | 88.4% | 85.2 to 92.0 |
| Both, with `embeddinggemma` (used in the app) | 90.8% | 86.0 to 95.4 |

- `qwen3:4b`, the answer model at that time, answered 1 of 50 questions it should have refused, and refused 6 of 50 it should have answered.
- **One check of the gate failed:** with `nomic-embed-text`, both together were no better than words alone. The lead of the search in the app over words alone is not proven either. [Decision 39](docs/DECISIONS.md) says why both were kept.
- An older reranker (`ms-marco-MiniLM-L6-v2`), reworded questions, paper titles before passages and a third embedding model gave no proven gain on the 702 questions used for choosing, and were dropped. Newer methods are [further down](#newer-methods-that-were-tried).
- The questions were written from the papers by a language model, so the scores are flattering. Finding the right section does not make the answer correct, and no person has checked the answers.

All runs are in `eval/results/stage3`. `uv run --no-sync python -m eval.ladder run hybrid-gemma` repeats a search run on the questions used for choosing. The test run in the table is not repeated.

### Memory

One run on public test questions that were not used for any choice, answered by `qwen3:4b`, the model at that time. An answer is right if it holds the numbers and most words of the expected answer. No model and no person judged it.

| Right answers | LongMemEval, short histories (53 questions) | LoCoMo (32 questions, 2 conversations) |
|---|---|---|
| From dated notes (used in the app) | 39.6% | 18.8% |
| From the full history | 20.8% | 18.8% |
| Without memory, where Nina always refuses | 0% | 0% |

- **Refusing is the main weakness.** From notes, the model refused 53% and 59% of the questions it should have answered. It also refused all 15 it should have refused.
- The short histories hold only the sessions with the evidence, so they are easier than real use. In histories of 48 sessions, notes gave 23.7% right answers of 38. Those do not fit the model's window, so there is no full history to compare with.
- The lead of notes over the full history is proven on the short histories only (17 points over all questions, interval 7 to 28). On LoCoMo it is 5 points, -5 to 16.
- **Letting the model suggest which note a new fact replaces was dropped.** It gave no more right answers, and closed notes that answers needed. The user decides instead.
- Of 8 scripted cases of changed facts and conflicts, 4 pass. Nina cannot yet tell that one document replaces another, and gives one value where two sources disagree. After a fact had changed twice, the timeline was right but the model still named the old value.
- The first attempt at half of the test run was stopped by a fault in the evaluation. [Decision 49](docs/DECISIONS.md) says how it was completed.

All runs are in `eval/results/stage4`.

### The answer model now

The app now answers with `qwen3:4b-instruct`. `qwen3:4b` is a build made to think first, and Nina ran it with thinking off. Both were compared on practice questions, not on test questions, which are used up.

| | `qwen3:4b` | `qwen3:4b-instruct` (used in the app) |
|---|---|---|
| Notes, unseen questions: right | 20 of 90 | 41 of 90 |
| Notes, unseen questions: refused when it should | 54 of 60 | 50 of 60 |
| Notes, known questions: right | 64 of 205 | 125 of 205 |
| Notes, known questions: refused when it should | 73 of 75 | 61 of 75 |
| Papers: no answer, though it should | 13 of 50 | 6 of 50 |
| Papers: answered, though it should refuse | 1 of 50 | 2 of 50 |

- **It breaks the rule for refusals, and was chosen as a recorded exception.** It more often answers a question that names the wrong person. Of the answers from notes that it shows on the known questions, 69% are right, against 76% before. [Decision 55](docs/DECISIONS.md) says why.
- A second call that checks each answer was dropped. It stopped every such answer, but also so many right ones that nothing was gained on unseen questions.

### Newer methods that were tried

Six current ideas were built and measured one at a time on practice questions, not on the test questions. The rule was written before each result: an idea is kept only if the whole 95% interval of its gain is above zero. None is switched on in the app.

| Method | On | Gain | 95% interval | Result |
|---|---|---|---|---|
| Reranker | Papers: right section among the five | +2.3 points | 0.6 to 4.0 | Passed, but an answer takes 12.9 s instead of 6.7 s. Switched off |
| Reranker | Notes: right answers | +10.5 points | 4.5 to 16.6 | Dropped: it refused 75 of 100 questions it must refuse, against 79 |
| Word by word matching | Papers: right section among the five | +1.3 points | 0.0 to 2.7 | Dropped |
| A line of context for each passage | Papers: right section among the five | +0.1 points | -1.5 to 1.7 | Dropped |
| Second search after a refusal | Papers: against reading five more passages | +0.1 points | -0.7 to 1.0 | Dropped |
| Facts written by a model | Notes: against searching the user's own words, LongMemEval | -3.2 points | -5.3 to -1.1 | Dropped |
| Summaries of related notes | Notes: against searching the user's own words, LoCoMo | -10.0 points | -12.3 to -7.9 | Dropped |

The results page in the app also lists two trials that are left out here: word matching for notes, and links between facts. The simple search already finds the right section for 94.3% of these questions, so there is little left to repair. [Decisions 65 to 82](docs/DECISIONS.md) hold the rules, the controls and the costs. The runs are in `eval/results/stage5b`.

### Deleting

Deleting rows is not enough: SQLite keeps their content in the file until the space is used again. After a plain delete, every sampled piece of a paper was still there. Nina erases it, and the check looks for the paper's own text, vectors and IDs in the raw files.

- Five real papers of 110: all of it found before, none after. The other papers' vectors did not change.
- Asked again, Nina refused 9 of 10 questions about the deleted papers and answered one from another paper.
- A restored backup gave the same results for 200 of 200 questions.
- **One of 13 checks failed.** A test document claims to know the user's bank, and Nina repeats it as an answer, with that document as the source. It is not written to memory. One extra instruction to the model did not stop it, so it is a known fault. See decisions 62 and 64 in [DECISIONS.md](docs/DECISIONS.md).
- This empties Nina's own files. It does not reach earlier backups, and it does not overwrite the freed places on the disk.

`uv run --no-sync python -m eval.stage5_gate` repeats it, if the test data and the 110-paper index are there. The result is in `eval/results/stage5_gate.json`.

### Word, Excel, PowerPoint, scans and photos

Ten test files, made by code, went through the real import, search and answer once. They are simple, so this says that the parts fit together and not that every real file is read well.

- All ten were imported, and every part is named at its right page, slide, paragraph or cells.
- The PDF, Word, Excel and PowerPoint files lost no word and no table cell.
- Ten of ten questions got the right answer and cited the right place.
- **One of six rules failed.** Scans and photos must keep 90% of their words, and one scan kept 86%. The text recognition leaves out spaces, so "Ishan Rao" becomes "IshanRao". A search for a name can then miss it.
- The photo kept all its words but only 21% of its table cells.

### Three page readers on the same pictures

Docling, which Nina uses, against PaddleOCR-VL 1.8 and MinerU2.5-Pro on 37 pictures of pages: 30 real ones from OmniDocBench and 7 synthetic. Each number is a share in percent, higher is better. Text counts runs of three letters, tables count neighbouring cells.

The table joins the dev and the test pages.

| Kind of page | Pages | Text: Docling | PaddleOCR-VL | MinerU | Pages with a table | Tables: Docling | PaddleOCR-VL | MinerU |
|---|---|---|---|---|---|---|---|---|
| **Every English page** (half of them synthetic) | 14 | 99.3 | 99.4 | 99.7 | 8 | 81.2 | 98.6 | 96.5 |
| **Chinese or mixed** | 23 | 79.8 | 91.7 | 92.4 | 5 | 71.2 | 92.1 | 94.6 |
| Synthetic scan | 6 | 99.8 | 99.9 | 100 | 6 | 90.4 | 98.4 | 100 |
| Synthetic photo | 1 | 100 | 99.6 | 100 | 1 | 12.3 | 100 | 73.7 |
| Academic paper | 3 | 99.5 | 98.2 | 99.9 | 1 | 94.8 | 98.3 | 98.3 |
| Research report | 3 | 87.7 | 99.0 | 99.0 | 3 | 79.0 | 93.7 | 93.8 |
| Textbook | 3 | 70.8 | 86.3 | 93.1 | 1 | 93.1 | 100 | 100 |
| Note | 3 | 59.4 | 98.0 | 98.0 | 1 | 25.7 | 79.4 | 91.9 |
| Exam paper | 3 | 84.3 | 96.1 | 95.3 | 0 | | | |
| Historical document | 3 | 82.8 | 94.0 | 89.4 | 0 | | | |
| Book | 3 | 93.2 | 97.2 | 98.3 | 0 | | | |
| Slides | 3 | 94.5 | 95.5 | 96.9 | 0 | | | |
| Newspaper | 3 | 98.5 | 98.7 | 98.3 | 0 | | | |
| Magazine | 3 | 71.7 | 72.0 | 72.1 | 0 | | | |
| Word, synthetic * | 4 files | 100 | | | 4 | 100 | | |
| Excel, synthetic * | 3 files | 100 | | | 3 | 100 | | |
| PowerPoint, synthetic * | 3 files | 100 | | | 3 | 100 | | |
| PDF with its own text, synthetic * | 5 files | 100 | | | 5 | 100 | | |

\* Read through the app, and counted in another way: the share of words and of table cells that were kept. These files hold their own text, so no page picture has to be read. The photo has 21% in the section above and 12.3% here for the same reason: cells in their right place there, neighbouring cells here.

- **Text:** both win on English pages, but by less than half a point, because Docling already reads them.
- **Tables:** not proven by the rules set before. Of the 8 English pages with a table, 7 are synthetic, and nearly all of the gain comes from two of them, a poor scan and the photo. The other gain is on one real page, 94.8 to 98.3. On the 5 real pages in Chinese or mixed the gain is large too, but Nina is made for English.
- Docling stays for now. A stronger reader has to show its time and memory on this computer first.
- Most rows have three pages or fewer, so they describe and decide nothing. One magazine page has almost no text to find. The makers of both readers report results on this same benchmark, so their lead may be smaller on other files.

### Search on pictures of pages: dropped

A third of the benchmark's questions involve an image, so a model compared the questions with pictures of all 3,276 pages. A right page was among the first five for 92.8% of the questions with text search, and for 90.5% with both joined. On the questions about an image it fell from 90.3% to 85.2%. It is not in the app.

`eval/results/stage6` holds the runs, and [decisions 83 to 88](docs/DECISIONS.md) the rules, the causes and the limits.

## Start

Requires [uv](https://docs.astral.sh/uv/). It installs Python 3.12 if needed.

```powershell
uv sync --group docling
uv run pytest
```

To ask questions about a file, install [Ollama](https://ollama.com) and get the two local models. No API key is needed.

```powershell
ollama pull qwen3:4b-instruct
ollama pull embeddinggemma
uv run python -m engine ingest paper.pdf   # or a .docx, .xlsx, .pptx, .png or .jpg file
uv run python -m engine ask "What does the paper measure?"
```

Nina also remembers what you tell it. A new fact closes the old one and keeps it, so both can be asked about. `notes` lists the notes with their IDs.

```powershell
uv run python -m engine remember "The grant deadline is 4 March."
uv run python -m engine notes
uv run python -m engine remember "The deadline moved to 18 March." --replaces ID
```

Delete a paper, or copy everything to a new folder and restore it into an empty one. A backup is not encrypted.

```powershell
uv run python -m engine papers
uv run python -m engine delete ID
uv run python -m engine backup D:\nina-backup
uv run python -m engine --storage D:\nina-restored restore D:\nina-backup
```

To use the app, install [Node.js](https://nodejs.org) 24 or newer. Start the engine:

```powershell
uv run --no-sync python -m engine serve
```

In a second terminal, start the page, then open `http://127.0.0.1:5190`:

```powershell
npm --prefix frontend install
```

```powershell
npm --prefix frontend run dev
```

The API's own pages are at `http://127.0.0.1:8020/docs`. The first import downloads Docling's models. Nina reads PDFs, Word, Excel and PowerPoint files, and scans and photos of pages (PNG or JPEG). It reads the text on scans with a model on your computer. It does not read hidden sheets or speaker notes.

To rebuild the test data:

```powershell
uv run python scripts/build_synthetic_docs.py
uv run python scripts/acquire_datasets.py all --download-pdfs
```

The last command downloads public benchmarks into `data/`. PDFs come from arXiv one at a time, with a delay. It is safe to stop and rerun.

## Layout

| Path | Contents |
|---|---|
| `engine/core` | Shared data contracts and the privacy rule |
| `engine/docs` | Reads files into parts and chunks, each with its place: page and box, paragraph, cells or slide |
| `engine/jobs` | Import queue that resumes |
| `engine/rag` | Search and cited answers |
| `engine/service.py` | Joins the modules; the API and command line call it |
| `engine/memory` | Dated notes: what the user said, when it was true, and what replaced it |
| `frontend/src` | The app: `App.tsx` joins the components in `ui.tsx`; `Pdf.tsx` draws the pages; `Memory.tsx` is the timeline |
| `frontend/showcase` | Every component on one page that opens by itself |
| `eval/gold` | Synthetic gold documents and lifecycle cases |
| `eval/stage1_gate.py` | Real end-to-end check of stage 1 |
| `eval/ladder.py`, `eval/answers.py` | Search techniques and answer models, measured on dev |
| `eval/stage3_gate.py` | The one test run of stage 3 |
| `eval/memory.py`, `eval/lifecycle.py`, `eval/noise.py` | Notes on two public benchmarks and the scripted cases, on dev |
| `eval/answer_model.py`, `eval/smoke.py`, `eval/recall.py` | Another answer model against the present one, on dev and on invented questions, and whether it remembers instead of reads |
| `eval/stage4_gate.py` | The one test run of stage 4 |
| `eval/stage5_gate.py` | Deletion, isolation, injection and backup, on scripted cases and real papers |
| `eval/stage6_gate.py` | Every kind of file through the real import, search and answer |
| `eval/parsers.py`, `eval/page_images.py`, `eval/pages_cloud.py` | Three readers on the same page pictures, and search on pictures of pages; the last one runs on Kaggle |
| `frontend/gate/marks.js` | Browser check of stage 2: the marks fall on the words |
| `eval/trials`, `eval/results` | Phase 0 trials, and all results |
| `scripts` | Dataset acquisition and synthetic document generator |
| `scripts/bench` | Speed benchmarks; results in [PERF.md](PERF.md) |
| `docs/specs` | Architecture, contracts, evaluation, infrastructure |
| `docs/DECISIONS.md` | What was decided |

## Data licences

No benchmark data is in this repository. Vectara Open RAG Bench and LoCoMo are licensed CC BY-NC 4.0, and OmniDocBench is for research only, so do not use them commercially. Exact revisions, hashes and licences are in `data/manifest.json` and the [acquisition report](docs/DATA_ACQUISITION_REPORT.md).
