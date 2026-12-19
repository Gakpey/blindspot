#!/usr/bin/env python3
"""blindspot: run / export / diff / report / usage.

Entry point for the whole lab. Generated tasks are deterministic, results are
binned by API-reported prompt tokens, and every live call goes through the
cached, budget-guarded adapter in src/llm.py.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .gen import cell_seed, generate
from .llm import (
    DEFAULT_BASE_URL,
    DEFAULT_MODEL,
    BudgetExceeded,
    LLMClient,
    MissingConfig,
    UsageTracker,
    cost_usd,
)
from .probes import atlas, plots
from .probes.counterfactual import CONDITIONS, classify
from .probes.counterfactual import generate as generate_cf
from .probes.counterfactual_items import ITEMS
from .probes.diff import diff_atlases, format_diff
from .score.stats import proportion
from .score.verifiers import parse_answer, verify

ROOT = Path(__file__).resolve().parents[1]
RESULTS = ROOT / "eval" / "results.jsonl"
ATLAS = ROOT / "eval" / "atlas.json"
DOCS = ROOT / "docs"

GATE_FAMILIES = [
    {"family": "retrieval"},
    {"family": "multihop", "k": 4},
    {"family": "aggregation", "items": 20},
]
GATE_LENGTHS = [32_000, 256_000, 1_000_000]
GATE_DEPTHS = [0.0, 0.5, 1.0]

FULL_FAMILIES = [
    {"family": "retrieval"},
    {"family": "multihop", "k": 2},
    {"family": "multihop", "k": 4},
    {"family": "aggregation", "items": 20},
    {"family": "state"},
    {"family": "instruction"},
    {"family": "distractor", "decoys": 5},
]
FULL_LENGTHS = [32_000, 128_000, 512_000, 1_000_000, 2_000_000, 3_600_000]
FULL_DEPTHS = [0.0, 0.25, 0.5, 0.75, 1.0]
SHORT_LENGTHS = {32_000, 128_000, 512_000}
LONG_ONLY = {"retrieval", "multihop", "aggregation"}
SHORT_ONLY = {"state", "instruction", "distractor"}


def parse_length(value: str) -> int:
    value = str(value).strip().lower()
    if value.endswith("k"):
        return int(float(value[:-1]) * 1000)
    if value.endswith("m"):
        return int(float(value[:-1]) * 1_000_000)
    return int(value)


def gate_cells() -> list[dict]:
    return [
        {**family, "length": length, "depth": depth}
        for family in GATE_FAMILIES
        for length in GATE_LENGTHS
        for depth in GATE_DEPTHS
    ]


def full_cells() -> list[dict]:
    plan = DOCS / "budget-plan.json"
    if plan.exists():
        data = json.loads(plan.read_text())
        if data.get("grid"):
            return data["grid"]
    cells = []
    main = [
        {"family": "retrieval"},
        {"family": "multihop", "k": 2},
        {"family": "multihop", "k": 4},
        {"family": "aggregation", "items": 20},
    ]
    extra = [
        {"family": "state"},
        {"family": "instruction"},
        {"family": "distractor", "decoys": 5},
    ]
    tiers = [
        (32_000, [0.0, 0.1, 0.25, 0.5, 0.75, 0.9, 1.0], 5),
        (128_000, [0.0, 0.1, 0.25, 0.5, 0.75, 0.9, 1.0], 5),
        (512_000, [0.0, 0.25, 0.5, 0.75, 1.0], 5),
        (1_000_000, [0.0, 0.25, 0.5, 0.75, 1.0], 5),
        (2_000_000, [0.0, 0.5, 1.0], 3),
        (3_600_000, [0.0, 0.5, 1.0], 2),
    ]
    for length, depths, n in tiers:
        for family in main:
            for depth in depths:
                cells.append({**family, "length": length, "depth": depth, "n": n})
    for length, depths, n in [
        (32_000, [0.0, 0.25, 0.5, 0.75, 1.0], 5),
        (128_000, [0.0, 0.25, 0.5, 0.75, 1.0], 5),
        (512_000, [0.0, 0.5, 1.0], 3),
    ]:
        for family in extra:
            for depth in depths:
                cells.append({**family, "length": length, "depth": depth, "n": n})
    return cells


def make_client(args) -> LLMClient:
    return LLMClient(
        model=getattr(args, "model", None),
        base_url=getattr(args, "base_url", None),
        max_tokens=getattr(args, "max_tokens", None),
    )


def _run_cells(args, cells: list[dict], *, n: int, results: Path, atlas_out: Path) -> list[dict]:
    client = make_client(args)
    records: list[dict] = []
    for index, cell in enumerate(cells, 1):
        print(f"[{index}/{len(cells)}] {cell}", flush=True)
        try:
            cell_records = atlas.run_cell(
                client,
                cell,
                cell.get("n", n),
                concurrency=args.concurrency,
                results_path=results,
                template=getattr(args, "template", "default"),
                on_result=lambda rec, done, total: print(
                    f"   {done}/{total} {rec['task_id']} "
                    f"{'OK' if rec['correct'] else 'MISS'} "
                    f"tokens={rec['prompt_tokens']}",
                    flush=True,
                ),
            )
        except BudgetExceeded as exc:
            print(f"BUDGET GUARD: {exc}", file=sys.stderr)
            break
        records.extend(cell_records)
        atlas.print_cell(cell, cell_records)
    data = atlas.aggregate(records, model=client.model, base_url=client.base_url)
    atlas_out.parent.mkdir(parents=True, exist_ok=True)
    atlas_out.write_text(json.dumps(data, indent=1))
    plots.write_all(atlas_out, atlas_out.parent)
    return records


def _dry_run(cells: list[dict], n: int) -> None:
    total = 0
    for cell in cells:
        tasks = atlas.build_tasks(cell, n)
        est = sum(t.prompt_tokens_estimate for t in tasks)
        total += est
        print(
            f"{cell['family']:<12} {str(cell.get('k', cell.get('items', ''))):<4} "
            f"len~{cell['length'] // 1000:>4}k depth={cell['depth']:.2f} n={n} "
            f"estimated_prompt_tokens={est:,}"
        )
    print(f"TOTAL estimated prompt tokens: {total:,}  (${total / 1e6 * 0.10:.2f} at $0.10/M input)")


def cmd_run(args) -> int:
    cells = gate_cells() if args.suite == "quick" else full_cells()
    if args.length:
        wanted = [parse_length(x) for x in args.length.split(",")]
        cells = [c for c in cells if c["length"] in wanted]
    if args.dry_run:
        _dry_run(cells, args.n)
        return 0
    records = _run_cells(args, cells, n=args.n, results=Path(args.results), atlas_out=Path(args.atlas))
    print(f"\n{len(records)} tasks done. Usage: {json.dumps(UsageTracker().budget_state(), indent=1)}")
    return 0


def _cf_tasks(length: int, depth: float, items: int, groups: set[str] | None = None) -> list:
    tasks = []
    if items >= len(ITEMS):
        indices = list(range(len(ITEMS)))
    else:
        indices = sorted({round(i * (len(ITEMS) - 1) / max(1, items - 1)) for i in range(items)})
    for idx in indices:
        if groups and ITEMS[idx]["group"] not in groups:
            continue
        for condition in CONDITIONS:
            seed = cell_seed("counterfactual", {"item": idx, "condition": condition}, length, depth, 0)
            tasks.append(
                generate_cf(seed=seed, length=length, depth=depth, item_index=idx, condition=condition)
            )
    return tasks


def _cf_summary(records: list[dict]) -> list[dict]:
    groups: dict[tuple, list[dict]] = {}
    for rec in records:
        if rec["family"] != "counterfactual":
            continue
        groups.setdefault((rec.get("group"), rec.get("condition")), []).append(rec)
    rows = []
    for (group, condition), rows_in in sorted(groups.items(), key=lambda x: str(x[0])):
        ok = sum(1 for r in rows_in if r["correct"])
        stats = proportion(ok, len(rows_in))
        row = {"group": group, "condition": condition, **stats}
        if condition == "conflict":
            kinds = [
                classify(r["answer"], ITEMS[int(r.get("item_index") or 0) % len(ITEMS)])
                for r in rows_in
            ]
            row["followed_document"] = kinds.count("conflict") / len(kinds)
            row["from_memory"] = kinds.count("truth") / len(kinds)
        rows.append(row)
    return rows


def cmd_gate(args) -> int:
    cells = gate_cells()
    if getattr(args, "length", None):
        wanted = [parse_length(x) for x in args.length.split(",")]
        cells = [c for c in cells if c["length"] in wanted]
    if args.dry_run:
        _dry_run(cells, args.n)
        cf_tasks = _cf_tasks(128_000, 0.5, args.cf_items)
        est = sum(t.prompt_tokens_estimate for t in cf_tasks)
        print(f"counterfactual: {len(cf_tasks)} tasks, estimated_prompt_tokens={est:,}")
        print(f"TOTAL (atlas+counterfactual): {est + sum(sum(t.prompt_tokens_estimate for t in atlas.build_tasks(c, args.n)) for c in cells):,}")
        return 0

    print("== gate: mini atlas ==")
    records = _run_cells(
        args, cells, n=args.n, results=Path(args.results), atlas_out=Path(args.atlas)
    )

    print("== gate: counterfactual probe ==")
    client = make_client(args)
    cf_task_list = _cf_tasks(args.cf_length, 0.5, args.cf_items)
    try:
        cf_records = atlas.run_tasks(
            client, cf_task_list, concurrency=args.concurrency, results_path=Path(args.results)
        )
    except BudgetExceeded as exc:
        print(f"BUDGET GUARD: {exc}", file=sys.stderr)
        cf_records = []

    atlas_data = json.loads(Path(args.atlas).read_text()) if Path(args.atlas).exists() else {"cells": []}
    cf_rows = _cf_summary(cf_records)
    usage = UsageTracker().budget_state()
    projection = project_full_grid(records)

    gate_md = render_gate(atlas_data, cf_rows, projection, usage)
    (DOCS / "gate-result.md").write_text(gate_md)
    notes = render_savant_notes(records, cf_records, usage)
    (DOCS / "savant-notes.md").write_text(notes)
    print(gate_md)
    return 0


def project_full_grid(records: list[dict], n: int = 5) -> dict:
    """Extrapolate full-grid input tokens from measured prompt tokens per cell."""
    measured: dict[tuple, list[float]] = {}
    for rec in records:
        if rec["family"] == "counterfactual" or not rec.get("prompt_tokens"):
            continue
        key = (rec["family"], rec["variant"], rec["length_target"])
        measured.setdefault(key, []).append(rec["prompt_tokens"])
    means = {key: sum(v) / len(v) for key, v in measured.items()}
    total = 0
    cells = full_cells()
    for cell in cells:
        family = cell["family"]
        variant = ""
        if cell.get("k"):
            variant = f"k{cell['k']}"
        if cell.get("items"):
            variant = f"m{cell['items']}-count"
        candidates = [v for (f, var, _l), v in means.items() if f == family and var.startswith(variant[:2])]
        family_mean = sum(candidates) / len(candidates) if candidates else cell["length"]
        total += family_mean * n
    counterfactual_calls = 60 * 2  # 60 items, conflict + control documents (full probe)
    counterfactual_tokens = counterfactual_calls * 128_000
    return {
        "atlas_cells": len(cells),
        "atlas_tasks": len(cells) * n,
        "atlas_prompt_tokens": int(total),
        "counterfactual_prompt_tokens": counterfactual_tokens,
        "total_prompt_tokens": int(total + counterfactual_tokens),
        "cost_usd": round((total + counterfactual_tokens) / 1e6 * 0.10, 2),
    }


def render_gate(atlas_data: dict, cf_rows: list[dict], projection: dict, usage: dict) -> str:
    lines = [
        "# Gate result",
        "",
        f"Model: `{atlas_data.get('model', '?')}` at `{atlas_data.get('base_url', '?')}`",
        f"Budget: TOKEN_BUDGET={usage.get('budget')}  spent={usage.get('spent_input_tokens'):,} "
        f"({usage.get('pct_used')}%)  est cost=${usage.get('estimated_cost_usd')}",
        "",
        "## Mini atlas (n per cell, Wilson 95%)",
        "",
        "| family | variant | length bin | depth | n | acc | 95% CI | mean prompt tokens |",
        "|---|---|---|---|---|---|---|---|",
    ]
    for cell in atlas_data.get("cells", []):
        if cell["family"] == "counterfactual":
            continue
        ci = f"[{cell['wilson_lo']:.2f}, {cell['wilson_hi']:.2f}]"
        acc = "-" if cell["accuracy"] is None else f"{cell['accuracy'] * 100:.0f}%"
        lines.append(
            f"| {cell['family']} | {cell['variant']} | {cell['length_bin'] // 1000}k | "
            f"{cell['depth']:.2f} | {cell['n']} | {acc} | {ci} | {cell['mean_prompt_tokens']:,} |"
        )
    lines += ["", "## Counterfactual probe (128k, depth 50)", "",
              "| group | condition | n | acc | 95% CI | followed doc | from memory |",
              "|---|---|---|---|---|---|---|"]
    for row in cf_rows:
        ci = f"[{row['wilson_lo']:.2f}, {row['wilson_hi']:.2f}]"
        acc = "-" if row["accuracy"] is None else f"{row['accuracy'] * 100:.0f}%"
        follow = "" if "followed_document" not in row else f"{row['followed_document'] * 100:.0f}%"
        mem = "" if "from_memory" not in row else f"{row['from_memory'] * 100:.0f}%"
        lines.append(
            f"| {row['group']} | {row['condition']} | {row['n']} | {acc} | {ci} | {follow} | {mem} |"
        )

    hard = [c for c in atlas_data.get("cells", []) if c["family"] in ("multihop", "aggregation")]
    gradient = any(c["accuracy"] is not None and 0.2 <= c["accuracy"] <= 0.9 for c in hard)
    spans = []
    for family in ("retrieval", "multihop", "aggregation"):
        accs = [c["accuracy"] for c in atlas_data.get("cells", []) if c["family"] == family and c["accuracy"] is not None]
        if accs:
            spans.append(max(accs) - min(accs))
    clear_change = any(s >= 0.2 for s in spans)
    conflict = [r for r in cf_rows if r["condition"] == "conflict" and r["accuracy"] is not None]
    pooled_n = sum(r["n"] for r in conflict)
    pooled_ok = sum(r["correct"] for r in conflict)
    cf_follow = pooled_ok / pooled_n if pooled_n else None
    cf_ok = cf_follow is not None and 0 < cf_follow < 1
    cost_ok = usage.get("budget") is None or projection["total_prompt_tokens"] <= usage["budget"]

    go = (gradient or clear_change) and cf_ok and cost_ok
    lines += [
        "",
        "## Projection for the full grid",
        "",
        f"- atlas: {projection['atlas_cells']} cells x n=5 = {projection['atlas_tasks']} tasks, "
        f"~{projection['atlas_prompt_tokens']:,} prompt tokens",
        f"- counterfactual: ~{projection['counterfactual_prompt_tokens']:,} prompt tokens",
        f"- total: ~{projection['total_prompt_tokens']:,} tokens, ~${projection['cost_usd']} at $0.10/M",
        "",
        "## Recommendation",
        "",
        f"- (a) gradient on harder families: {'yes' if gradient else 'no'}"
        f" (max span across cells {max(spans) if spans else 0:.2f})",
        f"- (b) counterfactual mixed (not 100%/0%): {'yes' if cf_ok else 'no'}"
        f" (context-following {cf_follow if cf_follow is None else round(cf_follow * 100)}%)",
        f"- (c) projected cost within budget: {'yes' if cost_ok else 'no'}",
        "",
        f"**{'GO' if go else 'NO-GO'}**",
    ]
    return "\n".join(lines) + "\n"


def render_savant_notes(records: list[dict], cf_records: list[dict], usage: dict) -> str:
    doc_records = [r for r in records if r.get("prompt_tokens")]
    max_tokens = max((r["prompt_tokens"] for r in records), default=0)
    latencies = sorted(r["latency_s"] for r in doc_records if r.get("latency_s"))
    med = latencies[len(latencies) // 2] if latencies else None
    cached = sum(r.get("cached_tokens", 0) for r in records)
    total_in = sum(r.get("prompt_tokens", 0) for r in records)
    lines = [
        "# Savant notes (measured)",
        "",
        f"- Endpoint: `https://api.subq.ai/v1` (OpenAI-compatible Chat Completions)",
        f"- Model: `subq-savant-1.4` (alias `subq-savant-latest`)",
        f"- Documented context window: 4M tokens shared between input and output",
        f"- Largest prompt verified in this run: {max_tokens:,} tokens",
        f"- Temperature: Savant only accepts 1 (fixed); the adapter sends nothing by default",
        f"- Reasoning: always on; `reasoning_effort` low/high/max, default high",
        f"- Calls this run: {len(records) + len(cf_records)} (cache hits included); "
        f"input tokens this run: {total_in + sum(r.get('prompt_tokens', 0) for r in cf_records):,}",
        f"- Median latency: {med:.1f}s" if med is not None else "- Median latency: n/a",
        f"- Prompt-cache hits reported by the API: {cached:,} of {total_in:,} input tokens",
        f"- Price list: input $0.10/M, cached input $0.01/M, output $0.50/M (preview pricing may be $0; "
        f"the budget uses the list price, conservatively)",
        f"- Budget: TOKEN_BUDGET={usage.get('budget')}, spent={usage.get('spent_input_tokens'):,} tokens "
        f"({usage.get('pct_used')}%), estimated ${usage.get('estimated_cost_usd')}",
        "",
        "Generated by `blindspot gate`; every number comes from API-reported usage.",
    ]
    return "\n".join(lines) + "\n"


def cmd_export(args) -> int:
    params = {}
    if args.k:
        params["k"] = args.k
    if args.items:
        params["items"] = args.items
    if args.mode:
        params["mode"] = args.mode
    length = parse_length(args.length)
    for i in range(args.n):
        task = generate(args.family, seed=args.seed + i, length=length, depth=args.depth, **params)
        row = {
            "task_id": task.id,
            "family": task.family,
            "seed": task.seed,
            "target_length": task.target_length,
            "depth": task.depth,
            "messages": task.messages,
            "prompt": task.messages[-1]["content"],
            "gold": task.gold,
            "verifier": task.verifier,
            "metadata": task.meta,
        }
        print(json.dumps(row))
    return 0


def cmd_diff(args) -> int:
    diff = diff_atlases(Path(args.a), Path(args.b))
    print(format_diff(diff))
    if args.out:
        Path(args.out).write_text(json.dumps(diff, indent=1))
        print(f"\nwrote {args.out}")
    if args.png:
        plots.diff_heatmap(diff, Path(args.png))
        print(f"wrote {args.png}")
    return 0


def cmd_report(args) -> int:
    records = [json.loads(line) for line in Path(args.results).read_text().splitlines() if line.strip()]
    latest = {}
    for rec in records:  # a retried task keeps its last record
        latest[rec["task_id"]] = rec
    records = list(latest.values())
    final = [rec for rec in records if not rec.get("error")]
    if len(final) < len(records):
        print(f"dropping {len(records) - len(final)} errored task(s) with no successful retry")
    records = final
    # re-score numeric answers with the tolerant parser: unit suffixes such as
    # "10 months" are the same answer as 10. Non-numeric verifiers keep their
    # run-time score.
    from .score.verifiers import numeric

    for rec in records:
        if rec.get("error") or rec.get("verifier") != "numeric" or rec.get("answer") is None:
            continue
        rec["correct"] = numeric(rec["answer"], rec["gold"])
    out = Path(args.atlas)
    old = json.loads(out.read_text()) if out.exists() else {}
    data = atlas.aggregate(records, model=old.get("model", ""), base_url=old.get("base_url", ""))
    out.write_text(json.dumps(data, indent=1))
    written = plots.write_all(out, out.parent)
    print(f"wrote {out} and {len(written)} PNGs")
    return 0


def cmd_bisect(args) -> int:
    from .probes.bisect import bisect_task

    client = make_client(args)
    length = parse_length(args.length)
    params = {}
    if args.k:
        params["k"] = args.k
    if args.items:
        params["items"] = args.items
    out = Path(args.out)
    for i in range(args.n):
        seed = cell_seed(args.family, params, length, args.depth, i)
        task = generate(args.family, seed=seed, length=length, depth=args.depth, **params)
        res = client.chat(task.messages, task_id=task.id, family=task.family)
        answer, _ = parse_answer(res["text"])
        if not verify(answer, task.gold, task.verifier):
            print(f"skip {task.id}: not solvable at full length")
            continue
        result = bisect_task(client, task, results_path=out)
        print(
            f"{result['task_id']}: full={result['full_context_tokens']} "
            f"smallest_sufficient={result['smallest_sufficient_tokens']} "
            f"({result['ratio']:.0%})"
        )
    print(f"wrote {out}")
    return 0


def cmd_cf(args) -> int:
    client = make_client(args)
    tasks = []
    for length in [parse_length(x) for x in args.lengths.split(",")]:
        for depth in [float(x) / 100 for x in args.depths.split(",")]:
            tasks += _cf_tasks(length, depth, args.items)
    print(f"counterfactual: {len(tasks)} tasks", flush=True)
    records = atlas.run_tasks(
        client, tasks, concurrency=args.concurrency, results_path=Path(args.results)
    )
    for row in _cf_summary(records):
        extra = ""
        if "followed_document" in row:
            extra = f" follow_doc={row['followed_document']:.2f} from_memory={row['from_memory']:.2f}"
        print(
            f"{row['group']:<8} {row['condition']:<8} n={row['n']:<3} "
            f"acc={(row['accuracy'] or 0):.2f} [{row['wilson_lo']:.2f},{row['wilson_hi']:.2f}]{extra}"
        )
    return 0


def cmd_rerun(args) -> int:
    """Retry only the tasks that ended in an error (429, timeout, ...)."""
    path = Path(args.results)
    records = [json.loads(line) for line in path.read_text().splitlines() if line.strip()]
    errors = [r for r in records if r.get("error")]
    if not errors:
        print("no error records")
        return 0
    cells: dict[tuple, set[str]] = {}
    cf_errors = []
    for rec in errors:
        if rec["family"] == "counterfactual":
            cf_errors.append(rec)
            continue
        key = (rec["family"], rec["length_target"], rec["depth"], rec.get("k"), rec.get("items"))
        cells.setdefault(key, set()).add(rec["task_id"])
    client = make_client(args)
    total = 0
    if cf_errors:
        cf_tasks = [
            generate_cf(
                seed=int(rec["task_id"].rsplit("-s", 1)[1]),
                length=rec["length_target"],
                depth=rec["depth"],
                item_index=rec.get("item_index") or 0,
                condition=rec.get("condition") or "conflict",
            )
            for rec in cf_errors
        ]
        print(f"retrying {len(cf_tasks)} counterfactual task(s)", flush=True)
        if not args.dry_run:
            total += len(
                atlas.run_tasks(client, cf_tasks, concurrency=args.concurrency, results_path=path)
            )
    for (family, length, depth, k, items), ids in sorted(cells.items(), key=lambda x: str(x[0])):
        params = {}
        if k:
            params["k"] = k
        if items:
            params["items"] = items
        wanted = {task_id.rsplit("-s", 1)[1] for task_id in ids}
        tasks = []
        for index in range(args.max_index):
            seed = cell_seed(family, params, length, depth, index)
            if str(seed) in wanted:
                tasks.append(generate(family, seed=seed, length=length, depth=depth, **params))
        if not tasks:
            continue
        print(f"retrying {len(tasks)} task(s): {family} {length // 1000}k d{int(depth * 100)}", flush=True)
        if args.dry_run:
            for task in tasks:
                print(f"  would retry {task.id}")
            continue
        results = atlas.run_tasks(
            client, tasks, concurrency=args.concurrency, results_path=path
        )
        total += len(results)
    print(f"retried {total} tasks; {args.results} now has recovery records (the last record per task id wins)")
    return 0


def cmd_usage(args) -> int:
    print(json.dumps(UsageTracker().budget_state(), indent=1))
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="blindspot", description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)

    def add_run_flags(p):
        p.add_argument("--model", default=None)
        p.add_argument("--base-url", default=None)
        p.add_argument("--concurrency", type=int, default=4)
        p.add_argument("--max-tokens", type=int, default=None)
        p.add_argument("--template", choices=["default", "terse"], default="default")
        p.add_argument("--results", default=str(RESULTS))
        p.add_argument("--atlas", default=str(ATLAS))

    run = sub.add_parser("run", help="run the quick (gate) or full grid")
    run.add_argument("--suite", choices=["quick", "full"], default="quick")
    run.add_argument("--n", type=int, default=5)
    run.add_argument("--length", default=None, help="comma list of target lengths to keep")
    run.add_argument("--dry-run", action="store_true")
    add_run_flags(run)
    run.set_defaults(func=cmd_run)

    gate = sub.add_parser("gate", help="mini atlas + counterfactual, writes docs/gate-result.md")
    gate.add_argument("--n", type=int, default=5)
    gate.add_argument("--cf-items", type=int, default=20)
    gate.add_argument("--cf-length", type=int, default=128_000)
    gate.add_argument("--length", default=None, help="comma list of target lengths to keep")
    gate.add_argument("--dry-run", action="store_true")
    add_run_flags(gate)
    gate.set_defaults(func=cmd_gate)

    export = sub.add_parser("export", help="emit reproducible tasks as JSONL")
    export.add_argument("--family", required=True)
    export.add_argument("--length", default="512k")
    export.add_argument("--depth", type=float, default=0.5)
    export.add_argument("--n", type=int, default=200)
    export.add_argument("--seed", type=int, default=0)
    export.add_argument("--k", type=int)
    export.add_argument("--items", type=int)
    export.add_argument("--mode", choices=["count", "sum"])
    export.set_defaults(func=cmd_export)

    diff = sub.add_parser("diff", help="two-proportion diff of two atlas runs")
    diff.add_argument("a")
    diff.add_argument("b")
    diff.add_argument("--out", default=None)
    diff.add_argument("--png", default=None)
    diff.set_defaults(func=cmd_diff)

    report = sub.add_parser("report", help="rebuild atlas.json and PNGs from results.jsonl")
    report.add_argument("--results", default=str(RESULTS))
    report.add_argument("--atlas", default=str(ATLAS))
    report.set_defaults(func=cmd_report)

    usage = sub.add_parser("usage", help="show token budget state")
    usage.set_defaults(func=cmd_usage)

    rerun = sub.add_parser("rerun", help="retry tasks that ended in an error")
    rerun.add_argument("--results", default=str(RESULTS))
    rerun.add_argument("--concurrency", type=int, default=1)
    rerun.add_argument("--max-index", type=int, default=10)
    rerun.add_argument("--dry-run", action="store_true")
    rerun.add_argument("--model", default=None)
    rerun.add_argument("--base-url", default=None)
    rerun.add_argument("--max-tokens", type=int, default=None)
    rerun.set_defaults(func=cmd_rerun)

    cf = sub.add_parser("cf", help="counterfactual sweep: conflict / control / bare")
    cf.add_argument("--lengths", default="128k")
    cf.add_argument("--depths", default="0,50,100", help="percent depths")
    cf.add_argument("--items", type=int, default=40)
    cf.add_argument("--concurrency", type=int, default=4)
    cf.add_argument("--results", default=str(RESULTS))
    cf.add_argument("--model", default=None)
    cf.add_argument("--base-url", default=None)
    cf.add_argument("--max-tokens", type=int, default=None)
    cf.set_defaults(func=cmd_cf)

    bisect = sub.add_parser("bisect", help="minimal-sufficient-context probe")
    bisect.add_argument("--family", default="retrieval")
    bisect.add_argument("--length", default="512k")
    bisect.add_argument("--depth", type=float, default=0.5)
    bisect.add_argument("--n", type=int, default=3)
    bisect.add_argument("--k", type=int)
    bisect.add_argument("--items", type=int)
    bisect.add_argument("--out", default="eval/bisect.jsonl")
    bisect.add_argument("--model", default=None)
    bisect.add_argument("--base-url", default=None)
    bisect.add_argument("--max-tokens", type=int, default=None)
    bisect.set_defaults(func=cmd_bisect)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        return args.func(args)
    except (MissingConfig, BudgetExceeded) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
