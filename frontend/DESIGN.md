# Nina's design rules

Nina is for reading papers and checking answers against them. The interface stays quiet so that one thing stands out: the evidence.

## Colour

Tokens are at the top of `src/ui.css`. Change a colour there and nowhere else.

- **Marker (`--mark`)** is only for evidence: the words marked on a page and the number of the open passage. Never use it for decoration, status or buttons. It works because it is rare.
- **Accent (`--accent`)** is for what can be pressed or is selected, and for finished import steps.
- **Bad (`--bad`)** is for failures, always with an icon and words.
- Paper pages stay white in dark mode. They are shown as printed.
- Text has a contrast of at least 4.5:1 and control edges 3:1, in every palette and both modes.

Nina ships all five palettes and the user picks one in the app; Titan is the default. They are listed with the accent as it looks in dark mode: Titan (gold, blue marker), Lagoon (cyan, gold marker), Sierra (indigo, mint marker), Ember (coral, amber marker) and Olive (lime, pink marker). In light mode the accent is darkened until it can be read. `--bad` must differ from both the accent and the marker, so each palette sets its own. A new palette is added in four places: `src/ui.css`, `src/look.ts`, and the lists in `index.html` and `showcase/index.html`.

## Type

- A serif stack (Charter, Sitka Text, Georgia) is for words to read: answers and passages. It uses lining figures in answers, because results are often numbers.
- The system sans is for controls and labels.
- No web fonts. Nina is local and loads nothing from the network.

## Layout

- Wide: navigation, answer, paper, side by side. The divider moves between 30% and 70%.
- Up to 60rem: the paper covers the answer. The answer takes no focus until the paper closes, and focus returns to the citation that opened it.
- Up to 60rem the navigation takes no focus either while the paper covers it.
- Phone: navigation is a bar at the bottom, and targets are 44 px.
- Closing the paper returns focus at once, not a frame later. A late focus once took the Enter key from the question box.

## Honesty in the interface

- A refusal calls passages "closest", never "sources".
- Progress shows only the stages the engine reports. No made-up percentages or time left.
- A control that does nothing yet is left out. The list is in `docs/ui/interactions.md`.

## Motion

200 ms or less, transform, opacity and clip-path only. The marker sweep plays once when a passage opens, to lead the eye to it. The one loop is the small dot beside "Reading the closest passages", because a wait of several seconds needs a sign of life. It changes opacity only. Reduced motion turns all of it off.
