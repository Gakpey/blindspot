# Budget plan

`TOKEN_BUDGET = 630,000,000` input tokens. Every live call is recorded in
`data/usage.json` with API-reported prompt tokens; the adapter refuses calls once
95% is spent. Re-runs from the disk cache cost nothing.

Prices (docs.subq.ai, list): input $0.10/M, cached input $0.01/M, output $0.50/M.

## Allocation

| Slice | Tokens | Share | Purpose |
|---|---:|---:|---|
| Gate: mini atlas + counterfactual | 63,000,000 | 10% | Section 5 of the brief, measured estimate |
| Full atlas | 380,000,000 | 60% | Length x depth x family grid, adaptive top-ups included |
| Counterfactual probe (full) | 80,000,000 | 13% | ~60 items, three conditions, several lengths/depths |
| Regression diff demo | 15,000,000 | 2% | Two prompt configurations, same suite |
| Minimal-evidence bisect (stretch) | 30,000,000 | 5% | Bisect context on a handful of solvable tasks |
| Reserve (retries, failed cells) | 62,000,000 | 10% | Honest re-runs, rate-limit retries |

Adaptive sampling (raising n where the Wilson interval is wide) is paid from the
atlas slice; it stops when the slice is exhausted.

## Atlas grid inside the atlas slice

Dense at short lengths, sparse at the longest:

| Length | Families | Depths | n |
|---|---|---|---|
| 32k, 128k | retrieval, multihop k=2/4, aggregation | 0, 10, 25, 50, 75, 90, 100% | 5 |
| 512k | same | 0, 25, 50, 75, 100% | 5 |
| 1M | same | 0, 25, 50, 75, 100% | 5 |
| 2M | retrieval, multihop k=4, aggregation | 0, 50, 100% | 3 |
| 3.6M | retrieval, multihop k=4, aggregation | 0, 50, 100% | 2 |

Sketch (API-reported tokens will override these estimates):

- 32k/128k/512k dense block: ~50M
- 1M block: ~75M
- 2M block (27 calls): ~54M
- 3.6M block (18 calls): ~65M
- extra families (state, instruction, distractor) at <=512k: ~7M

The counterfactual slice runs ~60 items (20 per group) at 128k, 20 items at 512k
and 10 at 1M, conflict + control conditions; the bare parametric control is
cheap. Depth sweep 0/50/100% at 128k.

## What is deliberately cut if the budget runs low

1. 3.6M cells (keep 2M)
2. extra depth steps at short lengths
3. the bisect stretch probe
4. adaptive top-ups

The gate and the four required families are never cut.
