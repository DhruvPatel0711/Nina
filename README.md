# Nina

A research assistant that runs on your own computer. Give it papers and notes. It answers with citations that open the page with the passage marked, or it refuses and shows the closest passages.

[![Nina answers a question about a paper, and the cited passage is marked on page 30](docs/nina-demo.jpg)](docs/nina-demo.mp4)

*Click the picture to play the recording. It shows the real app and local models, with the real waiting times. The mouse pointer was added, and the spoken question is a computer voice. Papers shown: [Pérez-Reche](https://arxiv.org/abs/2404.00822v2), and [Ódor and Karsai](https://arxiv.org/abs/2406.09983v2), both [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).*

| What was measured | Result | Kind of questions |
|---|---|---|
| The right section is among the five passages read | 90.8% (86.0 to 95.4) | Test: 173 questions about 20 papers, searched among 110 |
| The same, with a plain word search | 88.4% (82.1 to 94.2). The lead is not proven | Test: the same questions |
| Answers about papers that it should have refused | 2 of 50 | Practice |
| Refuses about papers, though it should answer | 6 of 50 | Practice |
| Right answers from notes | 41 of 90 | Practice, not seen before |
| Facts about the user noticed in a message | 20 of 22, and 1 wrong offer in 26 messages without a fact | Test, invented messages |
| Explaining selected text: answered, with its own passage cited | 19 of 20 | Practice, selections drawn by code |
| After a deletion, no text, vector or ID of the paper is left in Nina's files | 5 of 5 papers | Check on real papers |
| Checks for tricks, deletion and backup | 12 of 13. A sentence in a document can still fool it | Check, partly synthetic |

The brackets are 95% intervals. Practice questions were also used to make choices, so they are weaker evidence than test questions. The answer model in the app, `qwen3:4b-instruct`, was only measured on practice questions.

**Weak spot: scans and photos.** The text recognition leaves out spaces between words, so "Ishan Rao" can become "IshanRao", and a search for the name can miss it. One test scan kept 86% of its words, and the rule asked for 90%. A photo kept only 21% of its table cells. This is a [recorded exception](docs/DECISIONS.md) (decision 89), not a solved problem. PDFs with their own text do not have it.

More: the [case study](docs/CASE_STUDY.md), [every measurement](#what-was-measured), the [decisions](docs/DECISIONS.md) and the [plan](docs/PLAN.md).

## Start

Made and tested on Windows 11 with 16 GB of memory and a 4 GB graphics card. Other systems are not tested, except that the automatic tests also pass on Linux.

1. Install [Git](https://git-scm.com), [uv](https://docs.astral.sh/uv/), [Node.js](https://nodejs.org) 24 or newer, and [Ollama](https://ollama.com). Start Ollama. No account and no key is needed.
2. Get Nina:

   ```powershell
   git clone https://github.com/DhruvPatel0711/Nina.git
   cd Nina
   ```

3. Start it. The same command starts it every time:

   ```powershell
   uv run --group docling python -m engine start
   ```

The first start downloads about 4 GB: the Python packages and two models for Ollama. Then it builds the page and opens `http://127.0.0.1:8020`. The first paper downloads the reading models too, about 0.5 GB. Keep 8 GB of disk free.

**Try it:**

1. Download [this paper about infections](https://arxiv.org/pdf/2404.00822v2) (36 pages, by Francisco J. Pérez-Reche, CC BY 4.0).
2. Open **Library**, add the file and wait until it is ready. The first paper took almost 4 minutes on the computer above, because the reading models are downloaded first.
3. Open **Ask** and type: `What effect does heterogeneity between hosts have on the expected infection probability?`
4. Nina should answer that it reduces the probability, and cite the paper. Click the citation, and the page opens with the passage marked.
5. Ask `What is the boiling point of ethanol?` Nina should refuse and show the closest passages.

6. Type `The grant deadline is 4 March.` Nina notices that this is a fact about you and asks **Remember this?** Nothing is saved before you agree. `/remember` before a fact opens the same card.
7. Select a sentence in the open paper or in an answer. **Ask** puts it above the question box, and you type your question about it.

**Speak instead of typing (optional).** A microphone appears in Ask once the speech model is there: [Parakeet](https://huggingface.co/istupakov/parakeet-tdt-0.6b-v2-onnx) by NVIDIA (CC BY 4.0), about 0.6 GB, English only. It runs on your processor, and the recording is not kept. What you said lands in the box, so you can correct it before you ask.

```powershell
uv sync --inexact --group voice
uv run --no-sync hf download istupakov/parakeet-tdt-0.6b-v2-onnx encoder-model.int8.onnx decoder_joint-model.int8.onnx nemo128.onnx config.json vocab.txt
```

If port 8020 is in use, add `--port 8021`. Ctrl+C stops Nina. Everything it stores is in the folder `storage`.

### Command line

```powershell
uv sync --group docling
uv run --no-sync python -m engine ingest paper.pdf   # or a .docx, .xlsx, .pptx, .png or .jpg file
uv run --no-sync python -m engine ask "What does the paper measure?"
```

Nina also remembers what you tell it. A new fact closes the old one and keeps it, so both can be asked about. `notes` lists the notes with their IDs.

```powershell
uv run --no-sync python -m engine remember "The grant deadline is 4 March."
uv run --no-sync python -m engine notes
uv run --no-sync python -m engine remember "The deadline moved to 18 March." --replaces ID
```

Delete a paper, or copy everything to a new folder and restore it into an empty one. A backup is not encrypted.

```powershell
uv run --no-sync python -m engine papers
uv run --no-sync python -m engine delete ID
uv run --no-sync python -m engine backup D:\nina-backup
uv run --no-sync python -m engine --storage D:\nina-restored restore D:\nina-backup
```

Nina reads PDFs, Word, Excel and PowerPoint files, and scans and photos of pages (PNG or JPEG). It reads the text on scans with a model on your computer. It does not read hidden sheets or speaker notes.

### Development

Run the tests. They need no Ollama and no test data:

```powershell
uv run pytest
```

While you change the page, run the engine and the page apart, in two terminals, and open `http://127.0.0.1:5190`:

```powershell
uv run --no-sync python -m engine serve
```

```powershell
npm --prefix frontend install
npm --prefix frontend run dev
```

The API's own pages are at `http://127.0.0.1:8020/docs`.

To rebuild the test data:

```powershell
uv run python scripts/build_synthetic_docs.py
uv run python scripts/acquire_datasets.py all --download-pdfs
```

The last command downloads public benchmarks into `data/`. PDFs come from arXiv one at a time, with a delay. It is safe to stop and rerun.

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
- Docling stays. If many scans or photos are added, PaddleOCR-VL is the first to try.
- Most rows have three pages or fewer, so they describe and decide nothing. One magazine page has almost no text to find. The makers of both readers report results on this same benchmark, so their lead may be smaller on other files.

### Search on pictures of pages: dropped

A third of the benchmark's questions involve an image, so a model compared the questions with pictures of all 3,276 pages. A right page was among the first five for 92.8% of the questions with text search, and for 90.5% with both joined. On the questions about an image it fell from 90.3% to 85.2%. It is not in the app.

`eval/results/stage6` holds the runs, and [decisions 83 to 89](docs/DECISIONS.md) the rules, the causes and the limits.

## Layout

| Path | Contents |
|---|---|
| `engine/core` | Shared data contracts and the privacy rule |
| `engine/docs` | Reads files into parts and chunks, each with its place: page and box, paragraph, cells or slide |
| `engine/jobs` | Import queue that resumes |
| `engine/rag` | Search and cited answers |
| `engine/service.py` | Joins the modules; the API and command line call it |
| `engine/start.py` | The one command: gets what is missing, builds the page and opens it |
| `engine/memory` | Dated notes: what the user said, when it was true, and what replaced it |
| `frontend/src` | The app: `App.tsx` joins the components in `ui.tsx`; `Pdf.tsx` draws the pages; `Select.tsx` is the bar over selected text; `Memory.tsx` is the timeline |
| `frontend/showcase` | Every component on one page that opens by itself |
| `eval/gold` | Synthetic gold documents and lifecycle cases |
| `eval/stage1_gate.py` | Real end-to-end check of stage 1 |
| `eval/ladder.py`, `eval/answers.py` | Search techniques and answer models, measured on dev |
| `eval/stage3_gate.py` | The one test run of stage 3 |
| `eval/memory.py`, `eval/lifecycle.py`, `eval/noise.py` | Notes on two public benchmarks and the scripted cases, on dev |
| `eval/answer_model.py`, `eval/smoke.py`, `eval/recall.py` | Another answer model against the present one, on dev and on invented questions, and whether it remembers instead of reads |
| `eval/quote.py`, `eval/quote_answers.py`, `frontend/gate/selections.mjs` | Questions about selected text: where to search, whether the right passage is found, and orders hidden in the text |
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
| `docs/CASE_STUDY.md` | The problem, three decisions, one failure and the limits |
| `docs/DEMO.md` | What the demo recording shows, and how it was made |

## Data licences

No benchmark data is in this repository. Vectara Open RAG Bench and LoCoMo are licensed CC BY-NC 4.0, and OmniDocBench is for research only, so do not use them commercially. Exact revisions, hashes and licences are in `data/manifest.json` and the [acquisition report](docs/DATA_ACQUISITION_REPORT.md).
