# Demo recording

[nina-demo.mp4](nina-demo.mp4), 2 minutes 12 seconds, without sound. It shows the five moments of the [plan](PLAN.md).

## The papers

Both are licensed [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/), so they may be shown when the authors are named. Checked at arXiv for each paper on 2026-12-28.

| Paper | Authors | File |
|---|---|---|
| [Impact of heterogeneity on infection probability: Insights from single-hit dose-response models](https://arxiv.org/abs/2404.00822v2) | Francisco J. Pérez-Reche | `2404.00822v2.pdf` |
| [Epidemic-induced local awareness behavior inferred from surveys and genetic sequence data](https://arxiv.org/abs/2406.09983v2) | Gergely Ódor, Márton Karsai | `2406.09983v2.pdf` |

## How it was made

Recorded on 2026-12-28 by a script that types and clicks in real Chrome, running without a visible window, on the computer named in the [README](../README.md#start). Nothing was sped up or cut, and the answers are the ones the local model gave. The captions and the mouse pointer were added.

Not shown: both papers were imported before, and one question was asked first so that the answer model was loaded. The first question after a start takes longer.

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
| 4 | **Memory**: write `The grant deadline is 4 March.` and press **Remember**. Then write `The grant deadline moved to 18 March.`, press **Remember**, choose the old note, choose **No longer true**, and press **Save**. The timeline shows both. | Memory that changes |
| 5 | **Ask**: `When is the grant deadline?` Nina names 18 March. | Memory that changes |
| 6 | Ask: `What happened to the containment score during the Omicron wave in the United Kingdom?` Nina says that it dropped. | Real forgetting |
| 7 | **Library**: at `2406.09983v2.pdf` open **Delete** and hold **Hold to delete**. Wait for the receipt. | Real forgetting |
| 8 | **Ask** the same question as in step 6 again. Nina refuses, because the paper is gone. | Real forgetting |

Change the deadline only once. After two changes the model can name an old value, which is a known fault.
