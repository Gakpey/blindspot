# Export format

`blindspot export` emits one JSON object per line (JSONL), so tasks work as
evals, as RL environments, or as fixtures in another harness:

```
blindspot export --family multihop --k 4 --length 512k --n 200 > tasks.jsonl
blindspot export --family aggregation --items 20 --mode sum --n 50 > sum.jsonl
```

Every line is reproducible: the same `(family, seed, length, depth, params)`
always produces the same bytes, with no model in the loop.

## Fields

| field | meaning |
|---|---|
| `task_id` | stable id, e.g. `multihop-k4-512k-d050-s123456` |
| `family` | `retrieval`, `multihop`, `aggregation`, `state`, `instruction`, `distractor` |
| `seed` | integer seed; tasks in an export are `seed .. seed+n-1` |
| `target_length` | requested prompt length in tokens |
| `depth` | evidence depth, 0.0 = start of the context, 1.0 = end |
| `messages` | OpenAI-style chat messages (system + user) ready to send |
| `prompt` | the user message text, for harnesses that take a single string |
| `gold` | ground truth |
| `verifier` | how to score an answer (see below) |
| `metadata` | family-specific facts (entities, chain, host, matching bytes, rule, ...) |

## Answers and verifiers

The model is asked for strict JSON `{"answer": ...}`. Parse it leniently (the
`parse_answer` helper in `src/score/verifiers.py` accepts fences and prose
around the object), then apply the verifier:

| `verifier.type` | passes when |
|---|---|
| `exact` | normalized strings are equal (case, whitespace, edge punctuation ignored) |
| `numeric` | parsed numbers are equal within `tol` |
| `contains` | the gold string appears in the answer |
| `regex` | the answer matches `pattern` |
| `set` | comma/semicolon separated answer equals gold as a set |
| `instruction` | the answer matches `pattern` **and** contains the expected `value` |

## Notes

- `target_length` is a plan, not a guarantee: the generator is token-accurate
  to a few percent. Blindspot always bins results by the API-reported prompt
  token count.
- Filler is synthetic (logs, tables, code, prose) and entities are random, so
  answers cannot be memorised from a training set.
- For multi-hop, `metadata.chain` lists the reference chain in order; for
  aggregation, `metadata.bytes` lists the matching byte counts behind the gold
  sum.
