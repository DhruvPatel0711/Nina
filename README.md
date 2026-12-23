# Nina

A local-first engine that reads documents, answers questions with citations, and remembers what matters.

**Status: stage 2 of 7.** Add papers in the browser and ask about them. A question gets an answer whose citations open the PDF with the words marked, or an honest refusal with the closest passages. Search and answer quality are not measured yet. See the [plan](docs/PLAN.md).

## Start

Requires [uv](https://docs.astral.sh/uv/). It installs Python 3.12 if needed.

```powershell
uv sync --group docling
uv run pytest
```

To ask questions about a PDF, install [Ollama](https://ollama.com) and get the two local models. No API key is needed.

```powershell
ollama pull qwen3:4b
ollama pull nomic-embed-text
uv run python -m engine ingest paper.pdf
uv run python -m engine ask "What does the paper measure?"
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
| `engine/memory` | Empty until stage 4 |
| `frontend/src` | The app: `App.tsx` joins the components in `ui.tsx`; `Pdf.tsx` draws the pages |
| `frontend/showcase` | Every component on one page that opens by itself |
| `eval/gold` | Synthetic gold documents and lifecycle cases |
| `eval/stage1_gate.py` | Real end-to-end check of stage 1 |
| `frontend/gate/marks.js` | Browser check of stage 2: the marks fall on the words |
| `eval/trials`, `eval/results` | Phase 0 trials, and all results |
| `scripts` | Dataset acquisition and synthetic document generator |
| `docs/specs` | Architecture, contracts, evaluation, infrastructure |
| `docs/DECISIONS.md` | What was decided |

## Data licences

No benchmark data is in this repository. Vectara Open RAG Bench and LoCoMo are licensed CC BY-NC 4.0, and OmniDocBench is for research only, so do not use them commercially. Exact revisions, hashes and licences are in `data/manifest.json` and the [acquisition report](docs/DATA_ACQUISITION_REPORT.md).
