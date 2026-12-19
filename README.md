# Blindspot

A diagnostic lab for long-context language models: code-generated tasks with exact
ground truth that map where a model is strong and where it quietly fails, across
context length, position in the context, task type and difficulty.

Built for the SubQ Savant contest. Full write-up follows once the gate run is approved.

Status: gate prepared, waiting for `SUBQ_API_KEY` and `TOKEN_BUDGET`.

## Layout

```
src/llm.py      OpenAI-compatible adapter: disk cache, usage tracking, budget guard
src/gen/        seeded task generators (retrieval, multi-hop, aggregation)
src/probes/     atlas grid runner, counterfactual probe, diff, plots
src/score/      verifiers, Wilson intervals, two-proportion test
src/cli.py      blindspot run / export / diff / report / usage
web/            static lab, runs from committed results
```

## Run

```
cp .env.example .env   # set SUBQ_API_KEY and TOKEN_BUDGET
make gate             # mini atlas + counterfactual probe
make run              # full budgeted grid
make demo             # rebuild atlas + PNGs from committed results
```
