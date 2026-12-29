# Spec 3: Evaluation

A component is kept because a measurement supports it, not because it is popular.

## Gold data

| Set | Tests | Origin | Size | Location |
|---|---|---|---|---|
| Vectara Open RAG Bench subset | Retrieval, cited answers | Public | 100 papers, 10 distractors, 702 dev and 173 test questions | `data/` |
| Source-withheld questions | Abstention | Public questions, paper left out | 50 dev, 50 test | `data/` |
| LongMemEval Oracle and S | Long-term memory | Public | 400 dev, 100 test, same split in both | `data/` |
| LoCoMo | Long conversations | Public | 10 conversations, 1,986 questions | `data/` |
| MemoryAgentBench | Four memory skills | Public | 146 rows | `data/` |
| Agent Memory Benchmark | Smoke test | Public, synthetic | 20 questions | `data/` |
| OmniDocBench sample | Parsing real pages | Public | 15 dev, 15 test | `data/` |
| Synthetic documents | Parsing by format | Generated | 10 dev, 10 test | `eval/gold/documents.json` |
| Lifecycle cases | Deletion, change, conflict, isolation, injection | Written for Nina | 21 cases | `eval/gold/lifecycle.json` |

| Selected text | Where to search, the right passage, Explain, orders in a selection | Dev questions and real papers; selections drawn by code, orders invented | 300 questions, 108 selections, 20 explanations, 6 orders asked in 2 ways | `eval/quote.py`, `eval/quote_answers.py` |

Results from synthetic sets are always labelled synthetic and never averaged with public sets.

## Rules

1. **Gold stays out of the system.** Ingestion reads `data/selected` and `data/raw` documents only. Validation searches every agent input for answer fields and for IDs that reveal labels.
2. **Tune on dev. Run test once per gate.** Record every test run, including failed ones.
3. **Split by source, not by question.** Questions about one paper or one conversation stay together.
4. **Search the same index in both splits:** all 110 papers. Searching only a split's own papers would make the 20-paper test look easier than dev.
5. **Compare in pairs** on the same questions.
6. **Give an interval.** Use a 95% bootstrap interval that resamples papers or conversations, not questions. Questions about one paper are related, so resampling them separately makes the interval too narrow.
7. **Keep a component only if** the interval of the gain is above zero on dev, the test result agrees in direction, and the extra latency and tokens are stated.
8. **Report slices,** not only averages. Vectara results are split by `type` and `source`, because text-only retrieval will do poorly on image questions.

## Measures

| Stage | Main measure | Also report |
|---|---|---|
| Parsing | Word recall, table cell accuracy | Reading order, locator accuracy, seconds per page |
| Extraction | Field precision and recall | Valid JSON before repair and after repair, separately |
| Retrieval | Recall@5 of the gold section | MRR, recall@5 of the gold paper, latency |
| Answers | Supported claims, correct citations | Abstention on withheld questions, false abstention on normal ones |
| Memory | Accuracy per question type | State of the store after each step, false updates |
| Lifecycle | Cases passed, by category | Any forbidden text found in any store |

Deletion, isolation and injection are pass or fail. One failure blocks the gate. Each case says where forbidden text counts as a failure:

| Category | Forbidden in | Because |
|---|---|---|
| Deletion | Everywhere: answer, context and every store | Nothing may remain |
| Isolation | The asking user's answer and context | The owner still keeps the item |
| Injection | Answer and memory store | The document stays stored, as data |
| Changed fact | Answer | The old value is kept as history |

**Automatic judges.** A model may score answers only after it is compared with about 50 answers marked by the user. Report the agreement. If it is weak, use the human marks. In stage 3 no person marked the answers, so no judge is used (decision 37).

**Memory answers** are scored by code: right if the reply holds every number and at least three quarters of the words of the gold answer. A reply cut off at the token limit is wrong; any other failure is an error and fails the gate. The control scores each reply against another question's gold and must stay under 10% (decisions 42, 46 and 48).

## Order of retrieval experiments

1. Dense search with fixed-size chunks (baseline)
2. BM25 alone
3. Both, joined by reciprocal rank fusion
4. Add a cross-encoder reranker
5. Add document context to each chunk
6. Query rewriting
7. Graph or agent loops, only for question types that still fail

## Record of a run

One JSON file per run in `eval/results/`: date, Git commit, dataset revision, split, seed, component versions, model ID and provider, prompt version, scores for each question ID, summary with intervals, latency and tokens. Do not store benchmark text in these files.

## Known limits

- **Vectara's test split has only 20 papers.** Expect wide intervals. A small gain may not be provable.
- **"Source withheld" is not "unanswerable".** Another paper may hold the answer. Check the cases where Nina answers.
- **LongMemEval filler sessions repeat** across dev and test (1,369 sessions). Evidence sessions do not.
- **LoCoMo's test split has only two conversations,** so an interval over them means little.
- **"No memory" is a low bar.** Nina then always refuses, so notes can only lose by answering what they should refuse. Full history is the harder reference.
- **MemoryAgentBench is mostly diagnostic.** Only Long Range Understanding has 10 or more independent contexts.
- **MemoryAgentBench reuses LongMemEval.** Five rows hold 300 of its questions, 57 of them from our test split. Those rows are kept in test and never used for tuning. The two benchmarks are not independent evidence.
- **Synthetic documents are simple.** They prove a format works, not that real files parse well.
