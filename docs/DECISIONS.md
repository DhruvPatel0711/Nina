# Decisions

Settled 2026-12-23. When documents disagree, the newest one wins. Change a decision only by adding a dated entry that says why.

| # | Topic | Decision |
|---|---|---|
| 1 | Goal | Portfolio project, built for learning. Every design choice must be explainable in an interview. |
| 2 | Code | Claude writes all code and explains each design decision. |
| 3 | Root | `D:\Nina`, public GitHub repository. |
| 4 | Phase 0 scope | Scaffold, data, four specs proven by code and small trials. No parser, RAG or memory engine. |
| 5 | Acquisition script | One script, `scripts/acquire_datasets.py`, based on `acquire_datasets_v2.py` with fixes and tests. Python 3.12. |
| 6 | PDFs | Download the selected papers and the distractors, one at a time, with a delay. |
| 7 | RAG questions | Keep every valid question for the 100 selected papers, not only 150. |
| 8 | Test material | No user-written documents or questions. Gold comes from public benchmarks and synthetic files. |
| 9 | Specs | Architecture, data contracts, evaluation, infrastructure. Contracts are Pydantic models with tests. |
| 10 | Parsing gold | About 20 synthetic files with known content, plus a small OmniDocBench sample. This replaces the runbook's deferral of OmniDocBench. |
| 11 | Lifecycle and security gold | Scripted cases for deletion, changed facts, prompt injection and access isolation. Unanswerable questions are real questions whose source paper is withheld. |
| 12 | Human check | The user marks about 50 answers as supported or unsupported in the answering phase. |
| 13 | Private data | Version 1 uses public and synthetic data only. Routing code still blocks private data from cloud providers. |
| 14 | Build order | After phase 0, build one thin path first: PDF in, search, cited answer out. |
| 15 | UI | React with Vite on FastAPI, plus a showcase page, after the thin path works. |
| 16 | Git | Commit after each stage. Datasets are never committed. |
| 17 | Vector store | sqlite-vec (2026-12-23). Qdrant local mode blocks a second process. See spec 4. |
| 18 | First parser | Docling on CPU with ONNX OCR (2026-12-23). See spec 4. |
| 19 | Plan | [PLAN.md](PLAN.md) approved (2026-12-23). It is newer than specs 1 and 4, so deletion, MCP and backup move from the thin path to stage 5. |
| 20 | Deferred from spec 4 | Cache for model calls: stage 3, with the evaluation runner. Cancelling an import: when the interface needs it (2026-12-23). |
| 21 | Citations | The model picks passage numbers and code looks up the sources, so it cannot invent a citation. No valid number means abstain (2026-12-23). |
| 22 | Resuming | One worker at a time, held by a SQLite file lock that the system frees if the process dies. Rejected: a lease with a timeout, because a long parse can outlast it (2026-12-23). |
| 23 | Default data class | A new document is private unless its owner says public (2026-12-23). |
| 24 | OCR | Off in the app until stage 6, which adds scans. Until then a scan is refused with a reason. This narrows decision 18 (2026-12-23). |
| 25 | Text inside figures | Dropped, except captions. One dev paper had 956 loose labels in its figures. Stage 6 tests page-image search for figures (2026-12-23). |
| 26 | Cancelling an import | Stays out; settles decision 20. A dev paper imports in under a minute, others wait in a queue, and a closed app resumes. Cancelling would leave a paper that nothing can remove before stage 5, so it is looked at again there, with deletion (2026-12-23). |
| 27 | One question at a time | The page shows the latest question only. Each question is answered alone, so a chat history would suggest that Nina remembers the earlier ones. Memory is stage 4 (2026-12-23). |
| 28 | Frontend tests | Vitest with jsdom for the client, the page choice and one flow against an invented API. jsdom cannot draw a PDF, so the marks are checked in a real browser by `frontend/gate/marks.js` (2026-12-23). |
| 29 | How techniques are compared | Paired on the same dev questions. The interval draws papers, not questions, because questions about one paper are alike. Keep a technique only if the whole 95% interval of "right section among the five passages read" is above zero. Two controls must fail: another paper's gold (0% found), and randomly swapped sides (7 of 200 trials kept, about 5 expected) (2026-12-23). |
| 30 | Word search | Kept, beside search by meaning, joined by place in each list. Right section read for 92.9% of 702 dev questions against 88.8%: +4.1 points (+2.4 to +5.9). It runs on SQLite's own full-text index, so it adds no dependency (2026-12-23). |
| 31 | Paper title before each passage | Dropped: +1.1 points (-0.1 to +2.5) (2026-12-23). |
| 32 | Embedding model | `embeddinggemma` replaces `nomic-embed-text`: 94.3% against 92.9%, +1.4 points (+0.1 to +2.7). The pass is narrow and several techniques were tried, so the test split has to confirm it. `qwen3-embedding:0.6b` gave no gain: -0.1 (-1.7 to +1.5). The app re-indexes older papers at startup (2026-12-23). |
| 33 | Reranker | Dropped: -1.7 points (-3.7 to +0.3) with `ms-marco-MiniLM-L6-v2` over the first 30 passages. It helped 15 questions, hurt 27 and added about 2 s to each. The code stays switched off, so a better model can be tried (2026-12-23). |
| 34 | Rewording the question | Dropped: -1.0 points (-2.1 to 0.0), and it needs a chat call before every search (2026-12-23). |
| 35 | Search that ships | Meaning (`embeddinggemma`) and words, joined; five passages read. Checked on the PDFs as Docling reads them: the right paper is among the five passages for 99.9% of 702 dev questions. Only papers can be scored there, because Docling's sections are not the benchmark's (2026-12-23). |
| 36 | Answer model | `qwen3:4b` stays the default, because questions and papers are private and may not go to a cloud model. Measured on the same 100 dev questions: it wrongly refuses 13 of 50 it should answer, against 4 of 50 for both Gemini 3.5 Flash-Lite and `gpt-oss-120b` on Groq (18 points fewer; intervals -32 to -6 and -32 to -4). It answers 1 of 50 whose paper was withheld, against 2 and 3, too few to rank the models. In all 13 wrong refusals a passage of the right section was among the five read, so the model is the likelier cause, not the search (2026-12-23). |
| 37 | Marks on 50 answers | Replaces decision 12. The papers are too specialised for the user to judge, so at the user's request Claude Opus 5.6 marked the 50 answers with the model names hidden: 44 supported, 4 unsupported, 2 unsure. No person has checked these marks, so they are one model's opinion and not a human check. They cannot show that an automatic judge agrees with a person, so no judge is used and no support rate is claimed for Nina. The four unsupported ones: a passage about another subject, plain differences called significant, a purpose the passage does not give, and a wrong formula. About 17 answers per model are too few to rank the models (2026-12-23). |
| 38 | Rules for the one test run | Written before any test result was seen. The run compares only what ships with its starting points: meaning and words together over each alone, and `embeddinggemma` over `nomic-embed-text`. A kept step whose gain on test is zero or below is dropped: without `embeddinggemma`, the default goes back to `nomic-embed-text`; without a gain for words over meaning alone, word search is switched off; without a gain over words alone, meaning search is. The test answers then stay labelled with the search they were measured with. No choice is tuned afterwards and there is no second test run. The 173 questions come from only 20 papers, so a gain need not have its whole interval above zero there. One point is about two questions, so the small gain of `embeddinggemma` (1.4 points on dev) can reverse by chance (2026-12-23). |
| 39 | Result of the one test run | The gate failed one check. Meaning (`nomic-embed-text`) and words together gained 0.0 points over words alone (-3.8 to +4.2; 6 questions better, 6 worse). Decision 38 said meaning search is then switched off. The user chose to keep it, as an exception to that rule. Reason: the rule compared words with the old embedding model, not with the search in the app. That search found 90.8% against 88.4% for words alone: +2.3 points on test (-0.6 to +5.6) and +3.1 on dev (+1.6 to +4.7). Both numbers were worked out after the test result was seen, so they are weaker evidence, and on test the lead is not proven. It costs time: 248 ms at the median against 128 ms for words alone, and no answer tokens. The other checks passed: `embeddinggemma` over `nomic-embed-text` +2.3 points (0.0 to +4.9), and the search in the app over meaning alone +7.5 (+1.9 to +12.9). `qwen3:4b` answered 1 of 50 questions it should refuse and refused 6 of 50 it should answer (2026-12-23). |
| 40 | Import time | Corrects decision 26, which said a dev paper imports in under a minute. That was true for two short papers. Over all 110, two at a time, some long papers took many minutes, up to about 1,000 s. Imports still wait in a queue and resume, so cancelling stays out until stage 5 (2026-12-23). |
