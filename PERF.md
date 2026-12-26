# Speed

What was measured on 2026-12-26, on an i7-12650H with 16 GB memory and Windows 11, at commit 819c023.

## How

`scripts/bench/bench.py` holds one command for each operation. It does one warm-up and then five measured runs, one after the other. **No model runs in it:** a stand-in for Ollama answers at once, so the times are the engine's own share. The index is a temporary copy of the 110-paper index (7,985 passages) in `data/`, which is not in the repository. The questions and notes are made up.

Run each command as `uv run --no-sync python scripts/bench/bench.py NAME`. `--root` measures another checkout, and `--db` names the index to copy. It needs `psutil`, which comes with `uv sync --group docling`.

## Baseline

Requests go over HTTP. Their spread is the lowest and highest of five runs of 20 or 40 requests. "Current" is commit 2dd0abd. "Change" compares it with 819c023 measured again in the same sitting, so it can differ a little from the first two numbers. "None" means that the ranges overlap; no fix touches those parts.

| Operation | Command | Baseline median | Spread | Current | Change |
|---|---|---|---|---|---|
| `GET /documents`, 110 papers, p50 | `api` | 14.1 ms | 13.9 to 14.2 | 3.9 ms | -73% |
| `GET /documents`, 110 papers, p95 | `api` | 16.0 ms | 15.4 to 17.1 | 4.5 ms | -71% |
| `GET /memories`, 200 notes, p50 | `api` | 16.0 ms | 15.6 to 16.1 | 6.7 ms | -60% |
| `GET /memories`, 200 notes, p95 | `api` | 18.0 ms | 16.7 to 19.5 | 7.4 ms | -59% |
| `POST /search`, p50 | `api` | 127 ms | 124 to 130 | 65 ms | -48% |
| `POST /search`, p95 | `api` | 146 ms | 140 to 148 | 82 ms | -42% |
| `POST /ask` without the models, p50 | `api` | 128 ms | 121 to 137 | 72 ms | -47% |
| `POST /ask` without the models, p95 | `api` | 153 ms | 144 to 161 | 91 ms | -41% |
| `POST /ask` without the models, 200 notes, p50 | `api` | 141 ms | 130 to 143 | 93 ms | -34% |
| `POST /ask` without the models, 200 notes, p95 | `api` | 159 ms | 152 to 163 | 116 ms | -25% |
| All Python tests | `tests` | 51.7 s | 50.8 to 53.5 | 30.1 s (27.0 to 60.4) | -44% |
| Page tests | `vitest` | 2.67 s | 2.62 to 2.86 | 3.09 s | none |
| Type check | `types` | 0.23 s | 0.22 to 0.24 | 0.24 s | none |
| Page build | `build` | 0.64 s | 0.57 to 0.87 | 0.64 s | none |
| Public-repository check | `public` | 0.65 s | 0.64 to 0.66 | 0.65 s | none |
| Page server start, cold / warm package cache | `page` | 547 / 566 ms | 541 to 566 / 555 to 581 | 549 / 556 ms | none |
| First page after a cold server start (first content) | `page` | 1,096 ms | 1,044 to 1,132 | 1,068 ms | none |
| Ask screen, largest content (LCP), cold / warm browser cache | `page` | 216 / 116 ms | 212 to 220 / 92 to 144 | 252 / 116 ms | none |
| Library screen, LCP, cold / warm browser cache | `page` | 220 / 116 ms | 216 to 232 / 100 to 144 | 228 / 112 ms | none |
| Slowest key press in the question box | `page` | 16 ms or less | the smallest step Chrome reports | 16 ms or less | none |
| Main script of the built page | `build` | 722 kB (217 kB gzip) | fixed | 722 kB (217 kB gzip) | none |
| Engine with nobody using it, processor | `idle` | 12.5 ms per second | 1.6 to 18.8 | 9.4 ms per second | none |
| Engine with nobody using it, disk writes | `idle` | 1.0 kB per second | 1.0 to 1.0 | 1.0 kB per second | none |
| Engine memory, 110 papers, highest | `idle` | 77 MB | | 77 MB | none |

Not measured: a database that Windows has not yet read from the disk (emptying that cache needs administrator rights), opening a PDF, and React re-renders.

With the real models, from earlier runs:

- **A question about papers:** 6.7 s at the median, of which search is 0.2 s (decision 74).
- **Importing a paper:** 84.8 s on average over the 110 papers, from the seconds that the import queue saved for each stage: reading the PDF 80.9, embedding 3.6, writing the index 0.26, cutting into passages 0.02.

The checks at 819c023 all pass: 232 Python tests, 48 page tests, type check, build and public check. The project has no linter.

## Where the time goes

"Trial" means that the fix was tried on a temporary copy, outside the project's code. Rows are sorted by the time they save for each use.

| # | Bottleneck | Evidence | Share of total time | Proposed fix | Risk |
|---|---|---|---|---|---|
| 1 | The answer model | Decision 74: 6.4 of 6.7 s. Only 55% of it fits on the graphics card. | 95% of a question | None allowed. The model, its window and the prompt were chosen for quality. | |
| 2 | Docling reads the PDF | Saved stage times. `engine/docs/parse.py:39` fixes eight threads; the processor has 16 logical ones. | 95% of an import | First profile one short public paper, then compare thread counts. The gain is unknown. It is a model run, so it needs a yes of its own. | Low, if the blocks found are the same |
| 3 | Tests wait for the disk after every small write | `cProfile` of all tests: SQLite's `execute` takes 23 of 64 s, and 4,044 notes are saved one by one. Trial: 25.3 s instead of 51.7 s, but one test failed, because the trial also touched the lock files. | About 50% of the tests | In tests only, switch off SQLite's wait for the disk (`PRAGMA synchronous=OFF`) for the store. The app keeps it. | Low. Tests that kill the process still hold. A power cut was never tested. |
| 4 | Search reads every passage row, twice, to see which ones the user may see | `VISIBLE` in `engine/core/store.py:39`: 27 ms each time, of which 22 ms is reading the table. Trial: a whole search 108.9 to 66.3 ms, same results for 10 questions. | 39% of a search, 0.6% of a question | An index on `chunks(embed_model, doc_id)`. It took 0.04 s to make and adds 0.35 MB. | **Database schema change.** `store.py` may also change in stage 5b. |
| 5 | Every request loads the system's list of web certificates again | `load_verify_locations`, called by `httpx.Client` in `engine/core/models.py:98`: 9.7 of 14 ms. Ollama is reached without encryption, so the list is not even used. Trial: 9 to 12 ms less for each request. | 69% of `GET /documents`, 0.2% of a question, about 5% of the tests | Load the list once for the process and share it. The checks stay the same. | Low |
| 6 | The PDF reader loads with the first screen | 792 of 1,463 kB of the page's code before it is made smaller. Trial: LCP 212 to 164 ms with a cold browser cache, no clear change with a warm one. | 23% of the first visit | Load `Pdf.tsx` when a paper is opened. | Low, but the first paper opens later |
| 7 | With notes, a question is embedded twice | Two embedding calls for each question, `engine/service.py:205` and `:209` | Estimated at 1% of a question, not measured with the real model | Hand the first vector on | Touches `engine/rag/`, which may change in stage 5b |
| 8 | The idle worker looks for work twice a second | `work()` takes 2.5 ms, half of it the version of Docling | About 1% of one processor core | Remember the version | Low |

### Second look, after rows 3 to 5

The question was whether a large speedup was missed. **In the engine, no.** A search now takes 60 ms without HTTP: 28 ms compare the question with all 7,985 vectors, 10 ms match its words, about 10 ms turn 100 rows into checked objects, and the rest is spread out. A nearest-neighbour index would skip vectors, so it could miss passages, and it would save under 1% of a question. Opening the database for each request takes 1.4 ms. The large waits are still rows 1 and 2.

| # | Bottleneck | Evidence | Share of total time | Proposed fix | Risk |
|---|---|---|---|---|---|
| 9 | The Python tests run one after another | The same test files in three processes at once, beside the page tests and the build, ended in 16 s, against 33 s in a row | About 50% of the tests | `pytest-xdist` as a development dependency, or a small script that starts three groups | A download. Tests that share a port or a file would show it. Three processes use more memory. |

### Done

- **Row 3, tests do not wait for the disk (`tests/conftest.py`):** 51.7 to 33.4 s, all 232 tests pass. The trial's 25.3 s was one run that also touched the lock files. In the final sitting it was 53.6 s (52.4 to 55.0) to 30.1 s (27.0 to 60.4). **Open:** two single runs took 30 to 34 s longer (66 and 60 s). That is close to SQLite's 30 s lock timeout in `store.py`, so a wait for a lock is a candidate. The computer slowing down is another, because the page server also started at half speed now and then. Neither is proven. Fifty more full runs showed no wait and no failure, but they ran three or four at a time, and the slow ones ran alone. While the tests run, the largest user of the processor is Windows' virus scanner, with 1.3 to 3 cores. It stays on.
- **Row 4, an index for what a user may see (`engine/core/store.py`):** old and new code were measured back to back. `POST /search` went from 129 ms (114 to 137) to 91 ms (84 to 96), and `POST /ask` without the models from 134 to 92 ms. With 200 notes it went from 152 to 100 ms. `GET /documents` does not use the index and stayed at 15 ms. An existing library gets the index when it is next opened. A first measurement was thrown away, because another project's tests kept the processor 48% busy.
- **Row 5, the certificate list is read once (`engine/core/models.py`):** measured back to back with the commit before. `GET /documents` went from 14.6 to 3.9 ms, `GET /memories` from 16.6 to 6.3 ms, and `POST /search` from 92 ms (87 to 97) to 76 ms (64 to 80). Certificates are checked as before.

### What stays the same for a user

A question about papers still takes about 6.7 s, because the answer model needs 95% of it. The fixes take about 0.06 s off. The final sitting measured the page twice: in the first pair the original commit looked much slower (LCP 544 ms), but its repeat gave 212 ms, so that pair was thrown away.

### Tried and rejected

- **Check access for each paper instead of each passage:** no change (27.6 ms against 27.1 ms). Reading the table is the cost, not the check.
- **A larger page cache for SQLite:** 100.6 ms against 108.9 ms with 64 MB, and slower with 16 MB. Both are inside the spread.
- **A faster bootstrap interval in `eval/runs.py`:** same results, but it saves 0.6 s of 50 s.
