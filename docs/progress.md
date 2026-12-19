# Progress

- Gate prep: repo scaffolded; adapter (cache, usage, budget guard), generators for retrieval / multi-hop / aggregation, counterfactual probe, atlas runner, CLI and plots written. Gate dry-run at n=5 estimates 57.9M atlas prompt tokens + 5.1M counterfactual tokens. Blocked on SUBQ_API_KEY and TOKEN_BUDGET.
- Gate checkpoint: 194/195 calls, GO recommendation (gradient in aggregation 0-60%, retrieval/multihop 100% to 1M, counterfactual follows doc 95%). Full grid projected 499M tokens / $49.87, within the 630M budget. Waiting for explicit go.
