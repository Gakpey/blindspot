# 60-second demo script

Recording at 1920x1080, `web/index.html` served locally. Prefer the full-run
data, not the gate subset.

| time | action | on screen |
|---|---|---|
| 0:00 | open the lab on Atlas | masthead, family tabs, heatmap |
| 0:04 | click `retrieval` | baseline grid, all cells annotated with n |
| 0:08 | click `▶ replay` | cells fill in timestamp order; say "each square is one cell, area is accuracy, n is always printed" |
| 0:20 | let the animation finish, click `aggregation` | the weak family appears |
| 0:24 | hover the worst aggregation cell | inspector: n, accuracy, Wilson interval, a failing prompt tail, model answer vs gold |
| 0:34 | click `Obedience` | context-following curve under conflict, plus the retrieval and no-document controls |
| 0:42 | point at the control stats | "it reads the document when the fact is true, and how often it overrides it when the document disagrees" |
| 0:46 | click `Difficulty` | accuracy vs hops / matching items, one series per length |
| 0:52 | click `Diff` | per-cell deltas with p-values from two configurations |
| 0:57 | end on the budget footer | "N tasks, X million tokens read, Y calls" |

Voiceover beats to hit: what Blindspot is (one line), why depth matters, why the
controls make the counterfactual honest, what the model team should do next.
