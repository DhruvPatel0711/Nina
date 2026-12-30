# Demo recording

[nina-demo.mp4](nina-demo.mp4), 2 minutes 32 seconds, in dark mode, without sound. It shows the five moments of the [plan](PLAN.md).

## The papers

Both are licensed [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/), so they may be shown when the authors are named. Checked at arXiv for each paper on 2026-12-28.

| Paper | Authors | File |
|---|---|---|
| [Impact of heterogeneity on infection probability: Insights from single-hit dose-response models](https://arxiv.org/abs/2404.00822v2) | Francisco J. Pérez-Reche | `2404.00822v2.pdf` |
| [Epidemic-induced local awareness behavior inferred from surveys and genetic sequence data](https://arxiv.org/abs/2406.09983v2) | Gergely Ódor, Márton Karsai | `2406.09983v2.pdf` |

## How it was made

Recorded on 2026-12-30 by a script that types and clicks in real Chrome, running without a visible window, on the computer named in the [README](../README.md#start). Nothing was sped up or cut, and the answers are the ones the local model gave. The mouse pointer was added. In step 5 a computer voice spoke the question, because the script has no microphone. This is the second take. In the first one the speech model wrote "grand deadline" for "grant deadline" and needed about 45 seconds, because it was not loaded yet. For the second, the question was spoken more clearly.

Not shown: both papers were imported before, and one question and a silent recording were sent first so that the models were loaded. The first use after a start takes longer.

To repeat it by hand, use a library of its own, so that no private paper or note can appear:

```powershell
uv run --group docling python -m engine --storage D:\nina-demo start
```

Add both papers in **Library**, wait until they are ready, and follow the steps.

## The steps

| # | Do this | It shows |
|---|---|---|
| 1 | **Ask**: `What effect does heterogeneity between hosts have on the expected infection probability?` Click the first citation. The page opens with the passage marked. Wait two seconds. | Ask and check |
| 2 | On the same answer, open **How this was found**. Scroll through it slowly, then close it. | See why |
| 3 | Ask: `What is the boiling point of ethanol?` Nina refuses and lists the closest passages. | Honest refusal |
| 4 | **Ask**: `The grant deadline is 4 March.` Nina asks whether to remember it. Press **Remember**. Then type `/remember The grant deadline moved to 18 March.`, press **Remember**, choose the old note, choose **No longer true**, and press **Save**. Open **Memory**: the timeline shows both. | Memory that changes |
| 5 | **Ask**: press the microphone, say "When is the grant deadline?", press it again, then Enter. Nina names 18 March. | Memory that changes |
| 6 | Ask: `What happened to the containment score during the Omicron wave in the United Kingdom?` Nina says that it dropped. | Real forgetting |
| 7 | **Library**: at `2406.09983v2.pdf` open **Delete** and hold **Hold to delete**. Wait for the receipt. | Real forgetting |
| 8 | **Ask** the same question as in step 6 again. Nina refuses, because the paper is gone. | Real forgetting |

Change the deadline only once. After two changes the model can name an old value, which is a known fault.
