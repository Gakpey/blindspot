# Gate result

Model: `subq-savant-1.4` at `https://api.subq.ai/v1`
Budget: TOKEN_BUDGET=630000000  spent=658,362 (0.1%)  est cost=$0.078312

## Mini atlas (n per cell, Wilson 95%)

| family | variant | length bin | depth | n | acc | 95% CI | mean prompt tokens |
|---|---|---|---|---|---|---|---|
| aggregation |  | 32k | 0.00 | 1 | 100% | [0.21, 1.00] | 32,265 |
| aggregation |  | 32k | 0.50 | 1 | 0% | [0.00, 0.79] | 32,249 |
| aggregation |  | 32k | 1.00 | 1 | 100% | [0.21, 1.00] | 32,270 |
| multihop |  | 32k | 0.00 | 1 | 100% | [0.21, 1.00] | 32,260 |
| multihop |  | 32k | 0.50 | 1 | 100% | [0.21, 1.00] | 32,902 |
| multihop |  | 32k | 1.00 | 1 | 100% | [0.21, 1.00] | 33,493 |
| retrieval |  | 32k | 0.00 | 1 | 100% | [0.21, 1.00] | 32,429 |
| retrieval |  | 32k | 0.50 | 1 | 100% | [0.21, 1.00] | 32,277 |
| retrieval |  | 32k | 1.00 | 1 | 100% | [0.21, 1.00] | 32,299 |

## Counterfactual probe (128k, depth 50)

| group | condition | n | acc | 95% CI | followed doc | from memory |
|---|---|---|---|---|---|---|
| world | bare | 1 | 100% | [0.21, 1.00] |  |  |
| world | conflict | 1 | 100% | [0.21, 1.00] | 100% | 0% |
| world | control | 1 | 100% | [0.21, 1.00] |  |  |

## Projection for the full grid

- atlas: 120 cells x n=5 = 600 tasks, ~550,250,250 prompt tokens
- counterfactual: ~15,360,000 prompt tokens
- total: ~565,610,250 tokens, ~$56.56 at $0.10/M

## Recommendation

- (a) gradient on harder families: no (max span across cells 1.00)
- (b) counterfactual mixed (not 100%/0%): no (context-following 100%)
- (c) projected cost within budget: yes

**NO-GO**
