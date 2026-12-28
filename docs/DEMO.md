# Demo recording: the script

About two minutes, no sound needed. It shows the five moments of the [plan](PLAN.md). Every question below was tried on the real models with exactly these two papers and notes (2026-12-28).

## The papers

Both are licensed [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/), so they may be shown when the authors are named. Checked at arXiv for each paper on 2026-12-28.

| Paper | Authors | File |
|---|---|---|
| [Impact of heterogeneity on infection probability: Insights from single-hit dose-response models](https://arxiv.org/abs/2404.00822v2) | Francisco J. Pérez-Reche | `2404.00822v2.pdf` |
| [Epidemic-induced local awareness behavior inferred from surveys and genetic sequence data](https://arxiv.org/abs/2406.09983v2) | Gergely Ódor, Márton Karsai | `2406.09983v2.pdf` |

## Before recording

1. Close other programs. Nina needs the memory, and nothing private can appear.
2. Start Nina with an empty library of its own, so your own papers and notes do not show:

   ```powershell
   uv run --no-sync python -m engine --storage D:\nina-demo start
   ```

3. Open **Library**, add both files, and wait until both are in the library. Do not record this wait.
4. Ask one question, so the answer model is loaded. Then reload the page.
5. Use a window of about 1280 by 720, in light mode. Turn off notifications.
6. In the Snipping Tool, choose the video mode and select only the browser window.

## The recording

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

## After recording

1. Watch it once. No private file name, message or browser tab may be visible.
2. The file must be an MP4 of at most 10 MB, the limit of a free GitHub account. If it is larger, trim it or record a smaller window.
3. On GitHub, open `README.md`, press the pencil, and drop the file where the comment says "Demo recording". GitHub puts in an address. Delete the line "A short demo recording will be here." and add under the address: `Papers shown: Pérez-Reche (arXiv 2404.00822) and Ódor and Karsai (arXiv 2406.09983), both CC BY 4.0.`
4. Commit the change there.
5. Stop Nina with Ctrl+C and delete the folder `D:\nina-demo`.
