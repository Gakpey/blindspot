# Findings

SubQ Savant 1.4, 1361 recorded calls through `https://api.subq.ai/v1`, binned by
API-reported prompt tokens. Intervals are Wilson 95%; every cell carries its n.
"Observed" is what the numbers show; "hypothesis" is my interpretation and is
labelled as such.

## 1. Aggregation collapses as context grows (observed)

Pooled accuracy on counting/summing matching log lines: **22% [16, 29], n=150**.

| length | 32k | 128k | 256k | 512k | 1M | 2M | 3.6M |
|---|---|---|---|---|---|---|---|
| accuracy | 36% | 31% | 7% | 8% | 12% | 17% | 0% |
| n | 42 | 35 | 15 | 25 | 24 | 6 | 3 |

Both variants fail (count 35%→9%; sum 53%→15% from 32k to 1M). The misses are
near misses, not confusion: counts come back 17-19 against a gold of 20, sums are
~10% low. The model finds the needle but loses a few of the many matching lines.

*Hypothesis*: the bottleneck is keeping many small targets active across a long
context, not retrieval or comprehension. This is the most useful signal here:
single-fact tasks are solved, multi-item aggregation is not.

## 2. Single-evidence tasks are solved up to 3.6M (observed)

- Retrieval: **99% [96, 100], n=150** (100% at every length bin from 128k to 3.6M).
- Multi-hop: **99% [97, 100], n=285**; k=4 at 1M **100% [87, 100] n=25**, at 3.6M
  **100% [76, 100] n=12**.
- A separate retrieval probe at **3,944,495 input tokens** answered correctly in
  129.5 s, so the usable window was verified to the top of the documented 4M.
- Distractor robustness (near-duplicates, revisions, negations): **100% [94, 100], n=59**.
- State tracking (scattered set/incr/delete): **100% [94, 100], n=59**.

The only multi-hop misses are two malformed final answers (a chain node instead
of the final code; a code with extra digits appended), not lost references.

## 3. A small position effect at the end of the context (observed, weak)

Multi-hop pooled by depth: start (0%) **100% [95, 100] n=75** vs end (100%)
**95% [87, 98] n=75**, two-proportion p=0.043. Retrieval shows no depth effect
(98% vs 98%). With one borderline p-value and n=75, treat this as a hint, not a
trend.

## 4. Instruction retention is rule-dependent, and one rule is ambiguous (observed)

| rule | accuracy | n |
|---|---|---|
| wrap in `<<...>>` | 100% | 14 |
| prefix `ID: ` | 100% | 15 |
| lowercase, "letters and digits only" | **12%** | 17 |
| wrap in `[...]` | 100% | 13 |

The lowercase rule fails because the model answers `kuk3533` where the value is
`KUK-3533`: it reads "letters and digits only" as "drop the hyphen". That is a
defensible reading of my rule, so this cell measures a spec ambiguity more than
retention. The three unambiguous rules are retained 100% even at 512k.

## 5. The document beats the model's memory (observed)

Counterfactual probe, 60 items in three groups, 128k/512k/1M, depths 0-100%:

- Document contradicts a well-known fact: **100% [98, 100] n=150** answered the
  document's value; **0%** answered from memory.
- Same document with the true fact (retrieval control): **100% [98, 100] n=150**.
- Same question with no document (parametric): **93% [88, 96] n=150**.

So context-following is essentially perfect and is *better* than memory: the
7-point gap between 99% and 93% is where Savant's memorised knowledge is weaker
than what it can read. No depth or length dependence was visible in the conflict
condition.

## Limitations

- Synthetic tasks with realistic corpora, not real user documents.
- n is 5 per cell at short lengths but 2-3 at 2M/3.6M, so long-length cells have
  wide intervals; no trend is claimed beyond what the intervals support.
- One fixed prompt template per family, never tuned on results.
- Savant fixes temperature at 1 and always reasons, so repeated calls vary even
  though the tasks are deterministic.
- The counterfactual set is 60 hand-written items probing common priors.
- Numeric answers are re-scored with a tolerant parser (unit suffixes like
  "10 months" count as 10); raw answers stay in `eval/results.jsonl`.
- A decoy log line could reuse the target host in a small fraction (~3%) of the
  earliest aggregation tasks; the generator now excludes it.
