# Gate result

Model: `subq-savant-1.4` at `https://api.subq.ai/v1`
Budget: TOKEN_BUDGET=630000000  spent=64,791,436 (10.28%)  est cost=$6.642627

## Mini atlas (n per cell, Wilson 95%)

| family | variant | length bin | depth | n | acc | 95% CI | mean prompt tokens |
|---|---|---|---|---|---|---|---|
| aggregation |  | 32k | 0.00 | 5 | 60% | [0.23, 0.88] | 32,259 |
| aggregation |  | 32k | 0.50 | 5 | 20% | [0.04, 0.62] | 32,244 |
| aggregation |  | 32k | 1.00 | 5 | 60% | [0.23, 0.88] | 32,253 |
| aggregation |  | 256k | 0.00 | 5 | 20% | [0.04, 0.62] | 258,851 |
| aggregation |  | 256k | 0.50 | 5 | 0% | [0.00, 0.43] | 258,849 |
| aggregation |  | 256k | 1.00 | 5 | 0% | [0.00, 0.43] | 258,837 |
| aggregation |  | 1000k | 0.00 | 5 | 20% | [0.04, 0.62] | 1,011,403 |
| aggregation |  | 1000k | 0.50 | 5 | 20% | [0.04, 0.62] | 1,011,376 |
| aggregation |  | 1000k | 1.00 | 5 | 0% | [0.00, 0.43] | 1,011,457 |
| multihop |  | 32k | 0.00 | 5 | 100% | [0.57, 1.00] | 33,021 |
| multihop |  | 32k | 0.50 | 5 | 100% | [0.57, 1.00] | 32,515 |
| multihop |  | 32k | 1.00 | 5 | 100% | [0.57, 1.00] | 32,710 |
| multihop |  | 256k | 0.00 | 5 | 100% | [0.57, 1.00] | 263,967 |
| multihop |  | 256k | 0.50 | 5 | 100% | [0.57, 1.00] | 262,004 |
| multihop |  | 256k | 1.00 | 5 | 100% | [0.57, 1.00] | 261,419 |
| multihop |  | 1000k | 0.00 | 5 | 100% | [0.57, 1.00] | 1,020,257 |
| multihop |  | 1000k | 0.50 | 5 | 100% | [0.57, 1.00] | 1,027,859 |
| multihop |  | 1000k | 1.00 | 5 | 100% | [0.57, 1.00] | 1,020,661 |
| retrieval |  | 32k | 0.00 | 5 | 100% | [0.57, 1.00] | 32,828 |
| retrieval |  | 32k | 0.50 | 5 | 100% | [0.57, 1.00] | 32,768 |
| retrieval |  | 32k | 1.00 | 5 | 100% | [0.57, 1.00] | 32,507 |
| retrieval |  | 256k | 0.00 | 5 | 100% | [0.57, 1.00] | 264,090 |
| retrieval |  | 256k | 0.50 | 5 | 100% | [0.57, 1.00] | 261,097 |
| retrieval |  | 256k | 1.00 | 5 | 100% | [0.57, 1.00] | 262,426 |
| retrieval |  | 1000k | 0.00 | 5 | 100% | [0.57, 1.00] | 1,035,707 |
| retrieval |  | 1000k | 0.50 | 5 | 100% | [0.57, 1.00] | 1,016,345 |
| retrieval |  | 1000k | 1.00 | 5 | 100% | [0.57, 1.00] | 1,028,862 |

## Counterfactual probe (128k, depth 50)

| group | condition | n | acc | 95% CI | followed doc | from memory |
|---|---|---|---|---|---|---|
| code | bare | 5 | 60% | [0.23, 0.88] |  |  |
| code | conflict | 6 | 100% | [0.61, 1.00] | 100% | 0% |
| code | control | 6 | 100% | [0.61, 1.00] |  |  |
| numbers | bare | 7 | 71% | [0.36, 0.92] |  |  |
| numbers | conflict | 7 | 86% | [0.49, 0.97] | 86% | 0% |
| numbers | control | 7 | 100% | [0.65, 1.00] |  |  |
| world | bare | 7 | 100% | [0.65, 1.00] |  |  |
| world | conflict | 7 | 100% | [0.65, 1.00] | 100% | 0% |
| world | control | 7 | 100% | [0.65, 1.00] |  |  |

## Projection for the full grid

- atlas: 159 cells x n=5 = 795 tasks, ~483,350,476 prompt tokens
- counterfactual: ~15,360,000 prompt tokens
- total: ~498,710,476 tokens, ~$49.87 at $0.10/M

## Recommendation

- (a) gradient on harder families: yes (max span across cells 0.60)
- (b) counterfactual mixed (not 100%/0%): yes (context-following 95%)
- (c) projected cost within budget: yes

**GO**
