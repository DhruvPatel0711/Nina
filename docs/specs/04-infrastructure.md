# Spec 4: Infrastructure

## Machine

| Part | Available | Use |
|---|---|---|
| GPU | RTX 3050 Laptop, 4 GB | Embeddings, reranker or one small quantized model at a time |
| CPU, memory | i7-12650H, 16 GB | Parsing, search, API |
| Disk | Data and model caches on `D:` | `C:` has little space left |

Python 3.12 is pinned. `uv.lock` fixes every package version. Large packages sit in optional groups (`docling`, `vectors`).

## Providers and privacy

`engine/core/routing.py` decides who may receive data, and tests cover it.

| Data | Local (Ollama) | Groq, Gemini, Kaggle, Colab |
|---|---|---|
| Public, synthetic | Yes | Yes |
| Private | Yes | No, raises an error |
| Unknown provider | | No, raises an error |

One private item makes the whole context private. Version 1 holds public and synthetic data only; the rule exists so that adding private data later is safe. Every model call must go through one client that calls `check_provider` first.

Keys come from environment variables. They are never logged, saved in results or committed.

## Storage

- **SQLite** holds records, jobs and full-text search. It uses WAL mode so the API can read while a worker writes.
- **Files** are stored once, by hash. Parsed output is stored by file hash and parser version.
- **Vectors:** sqlite-vec, chosen by the trial below.

## Jobs

Stages are parse, chunk, embed, index. Each stage saves its result under a key made of the file hash, stage and component version. A rerun skips finished stages, so an interrupted import continues where it stopped. Each key also includes the key of the stage before it, so a new parser version reruns everything after it. One worker runs at a time. An import ends when its paper is deleted: the running stage finishes, and its result is thrown away.

## Cache for model calls

The key is a hash of the provider, the model's own version, the address called and the whole request, so a changed prompt, schema or setting is a new key. Each entry keeps the first call's time and tokens, so a cached run still reports what the call cost. Private inputs are never cached, so the app itself uses no cache. Evaluations read it first, so a rate limit pauses a run and does not lose it.

## Free cloud GPUs

The memory benchmarks ran on Kaggle and Colab, because half of the answer model does not fit on this graphics card (decision 43). `scripts/build_kaggle.py` packs the committed code and one split of public data, `eval/kaggle/memory.ipynb` runs it on either site, and the halves are joined and judged here. The notebook stops if the model files are not the ones the app uses. The app itself never uses a cloud GPU.

Stage 5b measures its methods there too, because long tests do not run on the user's computer (decision 65). `python scripts/build_kaggle.py look` packs the questions and what the search found, without the gold answers, and `eval/kaggle/look.ipynb` runs the reranker on Kaggle and the word matching on Colab. Only the scores come back. `python scripts/build_kaggle.py answers rerank` then packs the requests to the answer model, one for each question and each order of the notes, and `eval/kaggle/answers.ipynb` has them answered there; the replies are scored here (decision 67). `python scripts/build_kaggle.py unused` packs the unused questions and the stored benchmark notes, and `eval/kaggle/unused.ipynb` searches, reranks and answers there, so that no model runs here (decision 69). `python scripts/build_kaggle.py facts` packs the notes in small groups, and `eval/kaggle/facts.ipynb` takes facts out of them on both graphics cards and finds the closest ones for each question (decision 72). `python scripts/build_kaggle.py last` packs the last three methods in one file, and `eval/kaggle/last.ipynb` runs them on both graphics cards (decisions 76 to 78). That package names the paper of each question, because one test leaves the paper out, but holds no gold section and no gold answer.

## Recovery

`backup FOLDER` writes a compacted copy of the database (`VACUUM INTO`, which reads one consistent state while Nina is in use), its checksum, and every file that the copy names. `restore FOLDER` checks the checksum and each PDF against its own hash, and fills only an empty storage folder. Both build the copy beside its place and rename it at the end, so a failure leaves nothing half done.

A backup is not encrypted. A paper deleted after it was made is still in it, and comes back with a restore. Nina does not keep a list of deleted papers to prevent that, because the list would remember them.

## Deletion

A deleted row is not an erased one. Measured on the index of 110 papers: after a plain delete, all 150 text samples and all 115 vectors of the paper were still in the database file. Three steps erase them, in this order:

1. `optimize` on both word indexes. They only mark a word as deleted until their parts are merged, and compacting copies those marks as they are.
2. `VACUUM`, which rebuilds the file without its free space. The other vectors and their search results stay the same.
3. A truncating checkpoint, so the write-ahead log is emptied too.

Stored files that no document names are removed first. A mark in the database (`user_version`) is set in the same transaction as the deletion and cleared only after all steps, so a crash or an open file delays the clean-up but does not lose it: the server tries again every 30 seconds. The receipt says whether it is finished.

**Limits:** this empties Nina's own files. It does not overwrite the freed places on the disk, which needs disk encryption or a tool for the drive. It does not reach backups, copies the user made, or what the model server still holds in memory for some minutes.

## Trial results, 2026-12-23

### Vector store: sqlite-vec

20,000 random vectors of 768 dimensions, 10 owners, 40 queries. The PDF downloads were running at the same time, so treat the times as approximate.

| | sqlite-vec 0.1.9 | Qdrant local 1.21.0 |
|---|---|---|
| Recall@10 | 100% | 100% |
| Median query | 59 ms | 238 ms |
| Insert all | 6 s | 212 s |
| Second process can read while open | Yes | **No** |
| Results belonging to another owner | 0 | 0 |
| Deleted items returned after reopening | 0 | 0 |

**Choice: sqlite-vec.** The API, worker and command line are separate processes, and Qdrant's local mode locks its folder. Vectors also live in the same file as the text and access rules, so one transaction can delete all of them. Both stores compare every vector here, so equal recall says nothing about quality.

**Limits:** search time grows with the number of vectors, and sqlite-vec has not reached version 1. Keep it behind an interface. Run Qdrant as a server if the median passes 200 ms. Measured on 2026-12-23 with 9,636 vectors: 73 ms at the median for the vector query alone, over 60 questions. A whole search takes about 250 ms, mostly to turn the question into a vector.

### Parser: Docling on CPU

Docling 2.159.1, 8 threads, dev half of the synthetic documents. The first run also downloads its models.

| File | Seconds | Words found | Table cells right | Has locations | Box inside gold box |
|---|---:|---:|---:|---|---|
| `syn-01-pdf.pdf` | 3.9 | 100% | 100% | Yes | 99% |
| `syn-03-pdf.pdf` | 14.3 | 100% | 100% | Yes | 100% |
| `syn-05-pdf2col.pdf` | 6.0 | 100% | 100% | Yes | 100% |
| `syn-07-docx.docx` | 0.1 | 100% | 100% | **No** | not measured |
| `syn-09-docx.docx` | 0.1 | 100% | 100% | **No** | not measured |
| `syn-11-xlsx.xlsx` | 0.0 | 100% | 100% | Yes | not measured |
| `syn-13-pptx.pptx` | 0.0 | 100% | 100% | Yes | not measured |
| `syn-15-pptx.pptx` | 0.1 | 100% | 100% | Yes | not measured |
| `syn-17-scan1.pdf` | 6.8 | 94% | 100% | Yes | not measured |
| `syn-19-scan3.pdf` | 3.8 | 95% | 75% | Yes | not measured |
| `dev-photo.jpg` | 5.7 | 98% | 79% | Yes | not measured |

`dev-photo.jpg` is made during the trial from `syn-01`, because the gold set's only photo is in the test half.

**Choice: Docling for the thin path.** It read text and tables from each format tried, in under 15 seconds per file without a GPU.

- **Word files have no locations.** The adapter numbers paragraphs and tables itself (since stage 6, decision 83).
- **Location accuracy is measured only for clean PDFs.** For scans, slides and sheets the trial shows that a location exists, not that it is right.
- **Poor scans lose table cells.** Two stronger parsers were tested on Kaggle: much better on some tables, not proven by the rules, and not switched on (decision 87).
- **Scans lose spaces between words,** so a word search can miss a name (decision 86).
- **The Office files that were tested are synthetic.** They lost nothing, but real ones may be less tidy.
- **OCR uses ONNX models.** RapidOCR's PyTorch weights are old pickle files, which can run code when loaded. PyTorch refuses them, and that check stays on.
- These files are simple. The score on real pages comes from the OmniDocBench sample in phase 1. PaddleOCR-VL and MinerU on Kaggle were not tried in phase 0.

Raw numbers are in `eval/results/`. Rerun with `uv sync --group docling --group vectors`, then `uv run python -m eval.trials.vector_store` or `eval.trials.docling_cpu`.
