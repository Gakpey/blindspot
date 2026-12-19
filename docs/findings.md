# Findings

SubQ Savant 1.4, 1271 recorded calls through `https://api.subq.ai/v1`, binned by
API-reported prompt tokens. Intervals are Wilson 95%; every cell carries its n.
"Observed" is what the numbers show; "hypothesis" is my interpretation and is labelled.

## 1. Aggregation collapses as context grows (observed)

Pooled accuracy on counting/summing matching log lines: **33/150 = 22% [16, 29]**.

| length | 32k | 128k | 256k | 512k | 1M | 2M | 3.6M |
|---|---|---|---|---|---|---|---|
| accuracy | 43% | 31% | 7% | 8% | 12% | 11% | 0% |
| n | 35 | 35 | 15 | 25 | 25 | 9 | 6 |

Count (24%, n=80) and sum (20%, n=70) fail alike. In the failures inspected, the misses
are near misses, not confusion: counts come back 17-19 against a gold of 20, and sums are
~10% low. The model finds matching lines but loses a few of them.

*Hypothesis*: the bottleneck is keeping many small targets active across a long context,
not retrieval or comprehension. This is the most useful signal here: single-fact tasks are
solved, multi-item aggregation is not.

## 2. The aggregation failure is not positional (observed)

Pooled by depth: start (0%) **8/40 = 20% [10, 35]** vs end (100%) **9/40 = 22% [12, 38]**,
two-proportion p=0.785. The failure is spread evenly, which supports the multi-target
hypothesis above rather than a lost-in-the-middle explanation.

## 3. Retrieval and multi-hop are at ceiling (observed)

- Retrieval: **149/150 = 99% [96, 100]**; 100% at every length bin from 128k to 3.6M.
- Multi-hop: **283/285 = 99% [97, 100]**; at 2M and above **30/30**.
- At 2M and above: retrieval **15/15**, multi-hop **30/30**.
- A separate retrieval probe at **3,944,495 input tokens** answered correctly in 129.5 s,
  so the usable window was verified to the top of the documented 4M.

The two multi-hop misses are malformed final answers (a chain node instead of the final
code; a code with extra digits appended), not lost references.

No depth effect survives the final sample: multi-hop depth 0% **75/75** vs depth 100%
**73/75**, p=0.155; retrieval p=0.314.

## 4. Distractors and state tracking are clean, but only to 512k (observed)

- Near-duplicate decoys, outdated revisions, negations: **59/59 = 100% [94, 100]**.
- Scattered set / increment / delete updates: **59/59 = 100% [94, 100]**.

Both families ran at 32k, 128k and 512k only - not at 1M or beyond.

## 5. The document wins over memory, at ceiling (observed)

Counterfactual probe: 60 items in three groups, each reused across placements (40 items at
128k x 3 depths, 20 at 512k, 10 at 1M), in three conditions. n=150 per condition is
60 items x placements, so the Wilson intervals (which assume independence) are optimistic.

- Contradicting document: **150/150** answered the document's value, **0%** from memory.
- Non-conflicting document (retrieval control): **150/150**.
- No document (parametric control): **140/150 = 93% [88, 96]**.

Two caveats: 100% is a ceiling, so the probe cannot tell "good" from "perfect"; and the
non-conflicting control contains the answer, so the gap to the no-document control is not a
clean memory comparison. What is supported: Savant follows a provided document and does not
override it with memorised facts at these lengths.

## Limitations

- Synthetic tasks with realistic corpora, not real user documents.
- n is 5 per cell at short lengths but 2-3 at 2M/3.6M; long-length intervals are wide.
- Not every family ran at every length (distractor, state and instruction: to 512k only).
- One fixed prompt template per family, never tuned on results.
- Savant fixes temperature at 1 and always reasons, so repeated calls vary.
- Instruction retention is excluded from the headline: three unambiguous rules were
  followed 100% (n=42), but the fourth rule's wording was ambiguous (the model dropped a
  hyphen), so its 12% is a flawed test rather than a retention failure.
- The minimal-evidence bisect is implemented (`blindspot bisect`) but was not run.
- Numeric answers are re-scored with a tolerant parser; raw answers stay in
  `eval/results.jsonl`.
- A decoy log line could reuse the target host in a small fraction (~3%) of the earliest
  aggregation tasks; the generator now excludes it.
