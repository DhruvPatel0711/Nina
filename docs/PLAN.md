# Build plan

Status: approved 2026-12-23. Phase 0 and stages 1 to 6 are built. Stage 3's gate failed one check, and the user accepted that as a recorded exception (decision 39). Stage 4's gate passed. Stage 5 is built, and its gate failed one of 13 checks (decision 62). Stage 5b is finished, and nothing from it is switched on (decision 82): the reranker passed its first rules for passages (decision 66) but makes an answer take about 13 s instead of 7 s on this computer, so the user keeps it switched off (decisions 74 and 75); with its order of the notes, more answers were right but four fewer questions were refused that must be (decision 68), and the same happened on unused questions, so it is dropped for notes (decision 71); word matching failed its rules and is dropped (decision 70); facts taken out of notes failed their rules and are dropped (decisions 72 and 73); so are context lines, a second search and summaries (decisions 79 to 81). Stage 6 is finished: the app part is built (decision 83), its test failed one of six rules because scans lose spaces between words (decision 86), the comparison of page readers is measured (decision 87) and search on page pictures is dropped (decision 88). The user accepted the failed rule as a recorded exception, and Docling stays (decision 89). Stage 7 is being built: the README, the start command, the case study and the demo recording are there (decisions 90 to 92). At the user's wish, Nina also notices facts in Ask and can listen (decisions 93 and 94). A practice run on 2026-12-28 followed the README from a fresh copy with empty package caches, on the computer Nina was made on: the start command, the first paper, a cited answer, a refusal, the card for a fact and the optional speech model all worked. The two Ollama models and the speech model were already there; the download of one Ollama model was tested apart. This does not replace the gate, which is still open: another person on another computer.

## The app

**Nina is a research assistant whose answers you can check.** You give it papers and notes. It answers with citations you can click, says when the evidence is missing, and remembers what you are working on.

Research papers are the main use case because the test data is research papers. The demo and the measurements then describe the same thing.

### Five moments the demo must show

1. **Ask and check.** Click a citation and the PDF opens at the page with the passage highlighted.
2. **Honest refusal.** Ask something the papers do not cover. Nina says so and shows the closest passages it found.
3. **See why.** A trace shows what each search step found, where it placed each passage, and the time and tokens used.
4. **Memory that changes.** Tell Nina a new fact. The old one is closed, not lost, and a timeline shows both with their sources.
5. **Real forgetting.** Delete a paper and see a receipt of what was removed from each store. Ask again and Nina abstains.

## Stages

Each stage ends with something that runs, a saved result, and a short talk-through. The next stage starts only after the gate passes and the user agrees.

### Stage 1: Thin path

One PDF in, cited answer out, through the API and a command line.

- Docling adapter, chunker that keeps page and box, SQLite store with sqlite-vec, job queue that resumes, vector search, answer with citations or abstention.
- One model client that enforces the privacy rule. It started with local `qwen3:4b` and `nomic-embed-text`, so no key is needed. Stage 3 changed the second to `embeddinggemma`, and decision 55 the first to `qwen3:4b-instruct`.
- Tests run on GitHub on every push.

**Gate:** a paper goes from upload to a cited answer. Ingesting it twice creates no duplicates. A killed import resumes. Every citation points to text that exists on that page.

### Stage 2: Interface

React with Vite: library, ask, and a PDF view with highlights. The showcase page comes first and is used to choose components.

**Gate:** demo moments 1 and 2 work in the browser, in light and dark, on a phone-width screen, and by keyboard. Passed 2026-12-23, with an emulated phone and no screen reader: `eval/results/stage2_gate.json`.

### Stage 3: Retrieval, by experiment

This is the main evidence in the project.

- Build the evaluation runner first: saved runs, paired comparison, intervals that resample papers.
- Run the ladder: vector, BM25, hybrid, reranker, contextual chunks, query rewriting. Compare two or three embedding models.
- Choose the answer model by measurement: local Qwen, Groq and Gemini free tiers.
- Mark about 50 answers. Changed on 2026-12-23: Claude marked them, not the user, so no automatic judge is used (decision 37).
- Add the trace view (moment 3) and a results page in the app.

Techniques are compared on the benchmark's own sections, because its gold labels name sections. The full app, which uses Docling chunks, is checked separately at paper level.

**Gate:** each technique has a keep or drop decision with an interval. The test split is run once. Withheld-source questions are reported with both kinds of mistake: answering when it should not, and refusing when it should answer. Run once on 2026-12-23: **failed one check of seven**. Meaning and words together were no better on test than words alone. Meaning search stays as a recorded exception (decision 39): `eval/results/stage3/test.json`.

### Stage 4: Memory

- Baseline: dated notes with sources and hybrid search, no model at write time.
- Then a model that proposes one of four actions: create, update, supersede, delete. Code validates and applies it. It is kept only if update accuracy rises without more false updates.
- The user approves new memories at first. Add the timeline (moment 4).

**Gate:** results on LongMemEval and LoCoMo against two references, no memory and full history. All changed-fact and conflict cases are reported. Run once on 2026-12-24: **passed**, with one half completed after a fault of our own (decision 49). Notes beat no memory on both benchmarks and full history on the short LongMemEval histories, which hold only the sessions with the evidence; against full history on LoCoMo nothing is proven. Model suggestions were dropped (decision 45), and 4 of the 8 scripted cases pass: `eval/results/stage4/test.json`.

### Stage 5: Trust

- Deletion across every store, with a receipt (moment 5). The proof looks for the content itself in the raw files.
- Backup and restore.
- An MCP server was planned and left out (decision 58).

**Gate:** every deletion, isolation and injection case passes. A restored backup gives the same search results. Run on 2026-12-24: **failed one check of 13**. A document can make Nina state something about the user that the user never said (decision 62). One change of the prompt did not fix it (decision 64): `eval/results/stage5_gate.json`.

### Stage 5b: Current RAG and memory methods, by experiment

Added on 2026-12-24 at the user's wish to learn them (decision 61). Each one is built, measured on dev and shown on the results page, also if it is dropped.

- Search: a current reranker, a short context written for each passage by a local model, matching word by word (late interaction, as in ColBERT), and a second search when the first finds too little.
- Memory: facts taken out of the notes and linked over time, and summaries that join related notes, each against the dated notes that Nina uses now.
- The exact models and the order are settled at the start of the stage. The user is asked before each download.

**Gate:** each method has a keep or drop decision with an interval, its time and its tokens. Passed on 2026-12-27 (decision 82): `eval/results/stage5b/`.

### Stage 6: Harder documents

- Word, Excel, PowerPoint, scans and photos in the app.
- Docling against PaddleOCR-VL and MinerU, run on Kaggle in batch, on the OmniDocBench sample.
- One experiment with page-image search. About a third of the Vectara questions involve images, and text search will miss many of those.

**Gate:** a table of parser quality by document type. A stronger parser is adopted only where it wins.

### Stage 7: Present it

- A README that opens with a short demo recording and the results table.
- One command to run it.
- A written case study: the problem, three decisions with evidence, one thing that failed, and the limits.
- Optional: a small public demo using only papers whose licence allows sharing.

**Gate:** someone else follows the README on a clean machine and gets a cited answer.

## If time is short

Build stages 1, 2, 3 and 7, then stop. That is a complete project. Add stage 4 next, because memory is what separates Nina from other document chat apps.

## Left out on purpose

| Not doing | Why |
|---|---|
| Accounts, teams, payments | One local user. Ownership fields already exist in the contracts. |
| Voices other than English, and spoken answers | The speech model knows English only (decision 94). |
| MCP server | The user has built two already, and no demo moment needs it (decision 58). |
| Training or fine-tuning models | Does not serve this goal, and the laptop has 4 GB of GPU memory. |
| LangChain or a similar framework | The search and memory steps are what the project must show and explain. |

## Learning check

At the end of each stage the user can, without notes:

1. draw how data moves through the new part;
2. explain one rejected option and the number behind it;
3. make one small change and get the tests to pass.

If one of these fails, we go over that part before moving on.

## What the user does

| When | Task |
|---|---|
| Before stage 3 | Create free Groq and Gemini keys and put them in `.env`. Never paste them in chat. |
| Stage 3 | None. Claude marked the 50 answers at the user's request (decision 37) |
| Stage 4 | Review the 21 lifecycle cases and add a few |
| Stage 6 | Sign in to Kaggle and run the prepared notebook |
| Stage 7 | None for the demo: Claude recorded it at the user's request (decision 92). Find another person for the gate |
