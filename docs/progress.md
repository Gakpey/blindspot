# Progress

- Gate prep: repo scaffolded; adapter (cache, usage, budget guard), generators for retrieval / multi-hop / aggregation, counterfactual probe, atlas runner, CLI and plots written. Gate dry-run at n=5 estimates 57.9M atlas prompt tokens + 5.1M counterfactual tokens. Blocked on SUBQ_API_KEY and TOKEN_BUDGET.
- Gate checkpoint: 194/195 calls, GO recommendation (gradient in aggregation 0-60%, retrieval/multihop 100% to 1M, counterfactual follows doc 95%). Full grid projected 499M tokens / $49.87, within the 630M budget. Waiting for explicit go.
- Full runs done: atlas (159 cells) + counterfactual sweep at 128k (depths 0/50/100), 512k and 1M. 1361 records, 418.9M/630M input tokens, ~$42.5 at list price. Aggregation is the weak family (22%); retrieval/multi-hop are at ceiling through 3.6M. 12 tasks hit 429s: recovery retry and a 3.9M window probe are in flight. Diff demo (default vs terse template at 32k) in flight. docs/findings.md written.
