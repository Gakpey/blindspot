# Savant notes (measured)

- Endpoint: `https://api.subq.ai/v1` (OpenAI-compatible Chat Completions)
- Model: `subq-savant-1.4` (alias `subq-savant-latest`)
- Documented context window: 4M tokens shared between input and output
- Largest prompt verified: **3,944,495 input tokens** (+408 output) in one call,
  129.5 s, correct retrieval answer. The grid also runs cells at 3.6M.
- Temperature: Savant only accepts 1 (fixed); the adapter omits it.
- Reasoning: always on; `reasoning_effort` low/high/max, default high. Reasoning
  bills as output.
- Calls: 1270 API calls plus one window probe; 1063 were non-cached.
- Latency: median 9.0 s, p90 61 s, 129.5 s at 3.94M tokens.
- Prompt cache: the API reported 4,224 cached input tokens out of 457.5M
  (0.001%). Every task carries a unique document, so there is no shared prefix
  to cache; the adapter still sends `prompt_cache_key` and puts the document
  before the question so a prefix could be reused.
- Price list: input $0.10/M, cached input $0.01/M, output $0.50/M. 457.5M input
  + 1.41M output is about $47 at list price; the model page currently lists
  preview pricing as free.
- Budget: `TOKEN_BUDGET=630,000,000`, spent **457,471,614** (72.6%), 172.5M
  remaining.

Largest-prompt probe output:

```json
{"length_target": 3900000, "ok": true, "prompt_tokens": 3944495,
 "completion_tokens": 408, "latency_s": 129.5,
 "answer": "{\"answer\": \"FDC-9935\"}", "gold": "FDC-9935"}
```

Every number comes from API-reported usage (`data/usage.json`).
