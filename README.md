# Nina

A local-first engine that reads documents, answers questions with citations, and remembers what matters.

**Status: stage 3 of 7.** Add papers in the browser and ask about them. A question gets an answer whose citations open the PDF with the words marked, or an honest refusal with the closest passages. Each answer can show how its passages were found. See the [plan](docs/PLAN.md).

## What was measured

One run on 173 public benchmark questions about 20 papers that were not used for any choice. Nina always searches all 110 papers and reads five passages.

| Search | Right section among the five | 95% interval |
|---|---|---|
| By meaning | 83.2% | 77.3 to 89.0 |
| By words (BM25) | 88.4% | 82.1 to 94.2 |
| Both, with `nomic-embed-text` | 88.4% | 85.2 to 92.0 |
| Both, with `embeddinggemma` (used in the app) | 90.8% | 86.0 to 95.4 |

- The local model `qwen3:4b` answered 1 of 50 questions it should have refused, and refused 6 of 50 it should have answered.
- **One check of the gate failed:** with `nomic-embed-text`, both together were no better than words alone. The lead of the search in the app over words alone is not proven either. [Decision 39](docs/DECISIONS.md) says why both were kept.
- A reranker, reworded questions, paper titles before passages and a third embedding model gave no proven gain on the 702 questions used for choosing, and were dropped.
- The questions were written from the papers by a language model, so the scores are flattering. Finding the right section does not make the answer correct, and no person has checked the answers.

All runs are in `eval/results/stage3`. `uv run --no-sync python -m eval.ladder run hybrid-gemma` repeats a search run on the questions used for choosing. The test run in the table is not repeated.

## Start

Requires [uv](https://docs.astral.sh/uv/). It installs Python 3.12 if needed.

```powershell
uv sync --group docling
uv run pytest
```

To ask questions about a PDF, install [Ollama](https://ollama.com) and get the two local models. No API key is needed.

```powershell
ollama pull qwen3:4b
ollama pull embeddinggemma
uv run python -m engine ingest paper.pdf
uv run python -m engine ask "What does the paper measure?"
```

Nina also remembers what you tell it. A new fact closes the old one and keeps it, so both can be asked about. `notes` lists the notes with their IDs.

```powershell
uv run python -m engine remember "The grant deadline is 4 March."
uv run python -m engine notes
uv run python -m engine remember "The deadline moved to 18 March." --replaces ID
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

The API's own pages are at `http://127.0.0.1:8020/docs`. The first import downloads Docling's models. Scanned PDFs are refused for now.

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
| `engine/docs` | PDF parsing and chunks, with page and box |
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
| `eval/stage4_gate.py` | The one test run of stage 4 |
| `frontend/gate/marks.js` | Browser check of stage 2: the marks fall on the words |
| `eval/trials`, `eval/results` | Phase 0 trials, and all results |
| `scripts` | Dataset acquisition and synthetic document generator |
| `docs/specs` | Architecture, contracts, evaluation, infrastructure |
| `docs/DECISIONS.md` | What was decided |

## Data licences

No benchmark data is in this repository. Vectara Open RAG Bench and LoCoMo are licensed CC BY-NC 4.0, and OmniDocBench is for research only, so do not use them commercially. Exact revisions, hashes and licences are in `data/manifest.json` and the [acquisition report](docs/DATA_ACQUISITION_REPORT.md).
