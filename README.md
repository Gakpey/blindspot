# Blindspot

**retrieval ✓ · multi-hop ✓ · aggregation ✗**

![Blindspot atlas](eval/atlas-overview.png)

A diagnostic lab for long-context language models. Blindspot generates tasks with exact,
programmatic ground truth, plants the evidence at controlled positions in contexts from 32k
to 3.9M tokens, and maps where a model is strong and where it quietly fails across **context
length, position in the context, task type and difficulty**. It also measures whether the
model follows the document in front of it or its own memorised knowledge, and it can diff
two model versions or prompt configurations cell by cell with a two-proportion test.

Built for the SubQ Savant contest; works against any OpenAI-compatible endpoint.

Reopen the lab from committed results with no API key:

```bash
make demo     # rebuilds eval/atlas.json, the PNGs and web/data.js; open web/index.html
```

## How I used SubQ Savant

- **Endpoint**: `https://api.subq.ai/v1` (OpenAI-compatible Chat Completions), model
  `subq-savant-1.4` (alias `subq-savant-latest`), key from `SUBQ_API_KEY`.
- **Window**: 4M tokens shared between input and output, per the SubQ docs. I verified
  **3,944,495 input tokens in a single call** (correct answer, 129.5 s), and the grid
  runs cells at 3.6M.
- **Real token counts**: every result is binned by the API-reported `usage.prompt_tokens`,
  never by my own estimate. The local estimate (cl100k) drifted by under 1.2% at 1M tokens,
  so bins and estimates agree closely; the raw numbers are in `eval/results.jsonl`.
- **Task generation**: every task is code-generated and reproducible from
  `(family, seed, length, depth)` with random entities, IDs and numbers, so no answer can be
  memorised. Contexts are realistic server logs, CSV tables, synthetic Python modules and
  prose; the evidence (a fact, a reference chain, matching log lines, state updates, an
  instruction, or decoys) is placed at a controlled depth: 0% = start, 100% = end.
- **Caching**: every request is cached on disk keyed by a hash of the full request, so reruns
  are free. The large document goes first and only the question varies at the end; each task
  sends a `prompt_cache_key` so Savant's prefix cache can hit, and `cached_tokens` is recorded
  from the API on every call (it was ~0% here, because every task has a unique document).
- **Budget control**: `TOKEN_BUDGET` caps total input tokens; `data/usage.json` is updated
  after every call from API-reported usage, and the adapter refuses calls past 95% of the
  budget. `docs/budget-plan.md` is the allocation, `docs/gate-result.md` the measured gate.

## What it measures

Six task families, all generated and scored by code: **retrieval** (one planted fact),
**multi-hop** (reference chains with k = 2, 3, 4, 6), **aggregation** (count or sum matching
events spread through logs), **state tracking** (scattered set/increment/delete updates),
**instruction retention** (a formatting rule early, verified by regex) and **distractor
robustness** (near-duplicate decoys, outdated revisions, negations).

Two probes: **Atlas** (accuracy across length × depth per family, with Wilson 95% intervals
and n on every cell) and **Reading vs remembering** (counterfactual documents against a
no-document parametric control and a non-conflicting retrieval control).

## Top findings

All numbers from the final `eval/atlas.json` (SubQ Savant 1.4, 1271 recorded calls). Intervals
are Wilson 95%.

1. **Aggregation collapses with length.** Counting/summing matching log lines: **33/150 =
   22% [16, 29]** pooled; **43% [28, 59] at 32k** (n=35) and 7-12% from 256k to 1M. Count
   (24%, n=80) and sum (20%, n=70) fail alike. In the failures inspected, the misses are near
   misses: counts of 17-19 against a gold of 20, sums ~10% low.
2. **The aggregation failure is not positional.** Accuracy at depth 0%: **20% [10, 35] n=40**;
   at depth 100%: **22% [12, 38] n=40** (p=0.785). *Hypothesis*: the bottleneck is keeping
   many small targets active across a long context, not finding one of them.
3. **Retrieval and multi-hop are at ceiling.** Retrieval **149/150 = 99% [96, 100]**,
   multi-hop **283/285 = 99% [97, 100]**. At 2M and above: retrieval **15/15**, multi-hop
   **30/30**. A separate probe retrieved a fact correctly at **3,944,495** input tokens.
4. **Distractors and state tracking are clean, but only tested to 512k.** Near-duplicate
   decoys, outdated revisions and negations: **59/59 = 100% [94, 100]**; scattered
   set/increment/delete updates: **59/59 = 100% [94, 100]**. Both families ran at 32k, 128k
   and 512k only.
5. **The document wins over memory, at ceiling.** With documents contradicting well-known
   facts, Savant answered the document's value **150/150** and the memorised value **0%**;
   non-conflicting control documents **150/150**; the same questions with no document
   **140/150 = 93% [88, 96]**.

## Reading vs remembering

60 counterfactual items (world facts, code constants, common numbers), each reused across
placements: 40 items at 128k × 3 depths, 20 at 512k, 10 at 1M, in three conditions. So
**n=150 per condition is 60 items × placements, not 150 independent items**, and the Wilson
intervals assume independence - they are optimistic.

- Contradicting document: **150/150** followed the document, 0% answered from memory.
- Non-conflicting document: **150/150**.
- No document: **140/150 = 93% [88, 96]**.

Two caveats: 100% is a ceiling, so the probe cannot distinguish "good" from "perfect"; and the
non-conflicting control simply contains the answer, so the gap to the no-document control is
not a clean memory comparison. What the data supports is that Savant reads what it is given
and does not override it with memorised facts at these lengths.

## Reuse it on another model, and diff versions

```bash
# any OpenAI-compatible endpoint
SUBQ_API_KEY=... SUBQ_BASE_URL=https://api.example.com/v1 SUBQ_MODEL=my-model \
  blindspot run --suite quick --model my-model --base-url https://api.example.com/v1

# diff two real runs (two prompt templates, or two models)
blindspot diff eval/atlas-default.json eval/atlas-terse.json --out eval/diff.json
```

`blindspot export --family multihop --k 4 --length 512k --n 200 > tasks.jsonl` emits
reproducible tasks (prompt, gold, verifier, metadata) usable as evals or RL environments; the
format is in `docs/export.md`.

## Limitations

- Tasks are synthetic: realistic corpora, but not a real user's documents.
- n is 5 per cell at short lengths but 2-3 at 2M/3.6M, so long-length cells have wide
  intervals; no trend is claimed beyond what the intervals support.
- Not every family ran at every length: distractor, state and instruction were tested to
  512k only.
- One fixed prompt template per family, never tuned on results.
- Savant fixes temperature at 1 and always reasons, so repeated calls vary even though the
  tasks are deterministic.
- The counterfactual design reuses items across placements and hits a ceiling; its intervals
  assume independence.
- Instruction retention is excluded from the headline: three unambiguous rules were followed
  100% (n=42), but the fourth rule's wording ("letters and digits only") was ambiguous - the
  model dropped a hyphen - so its 12% is a flawed test, not a retention failure.
- The minimal-evidence bisect probe is implemented (`blindspot bisect`) but was not run in
  this entry.
- Numeric answers are re-scored with a tolerant parser (unit suffixes like "10 months" count
  as 10); raw answers stay in `eval/results.jsonl`.
- A decoy log line could reuse the target host in a small fraction (~3%) of the earliest
  aggregation tasks; the generator now excludes it.

## How to run

```bash
cp .env.example .env            # SUBQ_API_KEY, TOKEN_BUDGET
make gate                      # mini atlas + counterfactual, writes docs/gate-result.md
make run                       # full budgeted grid
make report && make site       # rebuild eval/atlas.json, PNGs and web/data.js
make test                      # unit tests
make demo                      # report + site from committed results, no API key needed
```

Then open `web/index.html` (the lab is static and reads committed results).

## Repo layout

```
src/llm.py      OpenAI-compatible adapter: disk cache, usage tracking, budget guard
src/gen/        seeded task generators, one module per family
src/probes/     atlas runner, counterfactual, bisect, diff, findings, plots, site build
src/score/      verifiers, Wilson intervals, two-proportion test
src/cli.py      blindspot run / gate / cf / export / diff / report / rerun / bisect / usage
web/            static lab (atlas, difficulty, obedience, diff views)
eval/           results.jsonl, atlas.json, PNG heatmaps
docs/           savant notes, gate result, budget plan, findings, export format, demo script
```

## Links

- Repository: https://github.com/Gakpey/blindspot
- Announcement post: https://x.com/theysayJosh/status/2134208876585103858

## Licence

MIT. See `LICENSE`.
