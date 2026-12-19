# Blindspot

A diagnostic lab for long-context language models. Blindspot generates tasks with exact,
programmatic ground truth, plants the evidence at controlled positions in contexts from 32k
to 3.6M tokens, and maps where a model is strong and where it quietly fails across **context
length, position in the context, task type and difficulty**. It also measures whether the
model follows the document in front of it or its own memorised knowledge, and it can diff
two model versions or prompt configurations cell by cell with a two-proportion test.

Built for the SubQ Savant contest; works against any OpenAI-compatible endpoint.

![Blindspot atlas](eval/atlas-overview.png)

## How I used SubQ Savant

- **Endpoint**: `https://api.subq.ai/v1` (OpenAI-compatible Chat Completions), model
  `subq-savant-1.4` (alias `subq-savant-latest`), key from `SUBQ_API_KEY`.
- **Window**: 4M tokens shared between input and output, per the SubQ docs. I verified
  **3,944,495 input tokens in a single call** (correct answer, 129.5 s), and the grid
  runs cells at 3.6M.
- **Real token counts**: every result is binned by the API-reported `usage.prompt_tokens`,
  never by my own estimate. The local estimate (cl100k) drifted by under 1.2% at 1M tokens, so
  the bins and the estimates agree closely; the raw numbers are in `eval/results.jsonl`.
- **Task generation**: every task is code-generated and reproducible from
  `(family, seed, length, depth)` with random entities, IDs and numbers, so no answer can be
  memorised. Contexts are realistic server logs, CSV tables, synthetic Python modules and
  prose; the evidence (a fact, a reference chain, matching log lines, state updates, an
  instruction, or decoys) is placed at a controlled depth: 0% = start, 100% = end.
- **Caching**: every request is cached on disk keyed by a hash of the full request, so reruns
  are free. The large document goes first and only the question varies at the end, and each
  task sends a `prompt_cache_key` so Savant's prefix cache can hit; `cached_tokens` is recorded
  from the API on every call.
- **Budget control**: `TOKEN_BUDGET` caps total input tokens; `data/usage.json` is updated
  after every call from API-reported usage, and the adapter refuses calls past 95% of the
  budget. `docs/budget-plan.md` is the allocation, `docs/gate-result.md` the measured gate.

## What it measures

Six task families, all generated and scored by code: **retrieval** (one planted fact),
**multi-hop** (reference chains with k = 2, 3, 4, 6), **aggregation** (count or sum matching
events spread through logs), **state tracking** (scattered set/increment/delete updates),
**instruction retention** (a formatting rule early, verified by regex) and **distractor
robustness** (near-duplicate decoys, outdated revisions, negations).

Three probes: **Atlas** (accuracy across length × depth per family, with Wilson 95%
intervals and n on every cell), **Reading vs remembering** (counterfactual documents against
a no-document parametric control and a non-conflicting retrieval control), and **Minimal
evidence** (bisect the context while the answer stays correct).

## Top findings

1. **Aggregation collapses with length.** Counting/summing matching log lines:
   **22% [16, 29] n=150** pooled; 36% at 32k, 7-12% at 256k-1M. Misses are near misses
   (19 against a gold of 20; sums ~10% low), so the model finds the lines but loses a few.
   Single-fact tasks are solved, multi-item aggregation is not.
2. **Single-evidence tasks are solved to 3.6M.** Retrieval **99% [96, 100] n=150**,
   multi-hop **99% [97, 100] n=285**, distractors **100% [94, 100] n=59**, state tracking
   **100% [94, 100] n=59**. A separate probe retrieved a fact correctly at **3,944,495**
   input tokens, the top of the documented 4M window.
3. **A weak position effect at the end of the context.** Multi-hop at depth 0%: **100%
   [95, 100] n=75**; at 100%: **95% [87, 98] n=75** (p=0.043). One borderline test, treat
   as a hint.
4. **Instruction retention is rule-dependent.** Three unambiguous formatting rules are
   followed 100% (n=42); the "lowercase only" rule only 12% (n=17), because the model
   drops the hyphen from `KUK-3533` - a defensible reading of an ambiguous rule.
5. **The document beats memory.** Under contradictory documents Savant follows the
   document **100% [98, 100] n=150** and answers from memory **0%**; parametric accuracy
   on the same questions is **93% [88, 96] n=150**.

## Reading vs remembering

60 counterfactual items (world facts, code constants, common numbers), three conditions.
With a contradicting document: **100% [98, 100] n=150** answered the document's value,
0% from memory. With a non-conflicting document: **100% [98, 100] n=150**. Without a
document: **93% [88, 96] n=150**. Context-following is essentially perfect, and reading
beats the model's own recall by ~7 points.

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
- Sample sizes are small (n = 5 per cell at the gate, 2-5 in the full grid), so intervals are
  wide; cells are only compared when their intervals support it.
- One prompt template per family, fixed before any run and never tuned on results.
- Savant fixes temperature at 1 and always reasons, so run-to-run variance is not zero even
  though the tasks are deterministic; repeated samples are independent calls, not seeds of the
  model.
- The counterfactual items are a hand-written set of 60; they probe common priors, not every
  kind of memorised knowledge.
- The minimal-evidence probe is a stretch item and was cut if time ran short.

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
src/cli.py      blindspot run / gate / cf / export / diff / report / bisect / usage
web/            static lab (atlas, difficulty, obedience, diff views)
eval/           results.jsonl, atlas.json, PNG heatmaps
docs/           savant notes, gate result, budget plan, findings, export format, demo script
```

## Licence

MIT. See `LICENSE`.
