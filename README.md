# Nina

A local-first engine that reads documents, answers questions with citations, and remembers what matters.

**Status: phase 0.** The scaffold, data contracts, benchmark data and gold tests exist. The document, retrieval and memory engines are not built yet.

## Start

Requires [uv](https://docs.astral.sh/uv/). It installs Python 3.12 if needed.

```powershell
uv sync
uv run pytest
uv run python scripts/build_synthetic_docs.py
uv run python scripts/acquire_datasets.py all --download-pdfs
```

The last command downloads public benchmarks into `data/`. PDFs come from arXiv one at a time, with a delay. It is safe to stop and rerun.

## Layout

| Path | Contents |
|---|---|
| `engine/core` | Shared data contracts and the privacy rule |
| `engine/docs`, `rag`, `memory`, `jobs` | Modules, empty until their phase |
| `eval/gold` | Synthetic gold documents and lifecycle cases |
| `eval/trials`, `eval/results` | Phase 0 trials and their results |
| `scripts` | Dataset acquisition and synthetic document generator |
| `docs/specs` | Architecture, contracts, evaluation, infrastructure |
| `docs/DECISIONS.md` | What was decided |

## Data licences

No benchmark data is in this repository. Vectara Open RAG Bench and LoCoMo are licensed CC BY-NC 4.0, and OmniDocBench is for research only, so do not use them commercially. Exact revisions, hashes and licences are in `data/manifest.json` and the [acquisition report](docs/DATA_ACQUISITION_REPORT.md).
