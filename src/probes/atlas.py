"""Atlas probe: run a grid of generated tasks, score, aggregate with intervals."""
from __future__ import annotations

import json
import re
import threading
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
from pathlib import Path

from ..gen import cell_seed, generate
from ..llm import BudgetExceeded, LLMClient, cost_usd
from ..score.stats import proportion
from ..score.verifiers import parse_answer, verify
from .counterfactual import classify
from .counterfactual_items import ITEMS

LENGTH_LADDER = [32_000, 128_000, 256_000, 512_000, 1_000_000, 2_000_000, 3_600_000]
DEFAULT_RESULTS = Path("eval/results.jsonl")
DEFAULT_ATLAS = Path("eval/atlas.json")


def bin_length(tokens: int) -> int:
    return min(LENGTH_LADDER, key=lambda x: abs(x - tokens))


def variant_from_id(family: str, task_id: str) -> str:
    """Recover the variant from an id like multihop-k4-32k-d050-s123."""
    match = re.match(rf"^{re.escape(family)}-(.*?)(\d+)k-d(\d+)-s(\d+)$", task_id or "")
    if not match:
        return ""
    return match.group(1).rstrip("-")


def build_tasks(cell: dict, n: int, template: str = "default") -> list:
    family = cell["family"]
    params = {k: v for k, v in cell.items() if k not in ("family", "length", "depth", "n")}
    tasks = []
    for i in range(n):
        seed = cell_seed(family, params, cell["length"], cell["depth"], i)
        task = generate(family, seed=seed, length=cell["length"], depth=cell["depth"], **params)
        if template == "terse":
            task.messages[0] = {
                "role": "system",
                "content": 'Answer from the document only. Reply as JSON: {"answer": ...}.',
            }
        tasks.append(task)
    return tasks


def _evidence_excerpt(task) -> str | None:
    meta = task.meta
    bits = []
    if "entity" in meta:
        bits.append(f"{meta['entity']} :: {meta.get('attr', '')}")
    if "chain" in meta:
        bits.append(" -> ".join(meta["chain"]))
    if "host" in meta:
        bits.append(f"host={meta['host']} matching bytes={meta.get('bytes', [])[:5]}")
    if not bits:
        return None
    return " | ".join(bits)[:500]


def run_tasks(
    client: LLMClient,
    tasks: list,
    *,
    concurrency: int = 4,
    results_path: Path = DEFAULT_RESULTS,
    on_result=None,
) -> list[dict]:
    """Run tasks concurrently, append raw results, return them in task order."""
    results_path = Path(results_path)
    results_path.parent.mkdir(parents=True, exist_ok=True)
    write_lock = threading.Lock()
    out: dict[str, dict] = {}
    done = 0

    def one(task) -> dict:
        record = {
            "task_id": task.id,
            "family": task.family,
            "variant": task.meta.get("variant", ""),
            "seed": task.seed,
            "length_target": task.target_length,
            "depth": task.depth,
            "gold": task.gold,
            "verifier": task.verifier["type"],
            "style": task.meta.get("style"),
            "k": task.meta.get("k"),
            "items": task.meta.get("items"),
            "mode": task.meta.get("mode"),
            "group": task.meta.get("group"),
            "condition": task.meta.get("condition"),
            "item_index": task.meta.get("item_index"),
            "ts": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        }
        try:
            res = client.chat(
                task.messages,
                task_id=task.id,
                family=task.family,
                prompt_cache_key=task.id,
                meta={"length_target": task.target_length, "depth": task.depth},
            )
        except BudgetExceeded:
            raise
        except Exception as exc:  # record failures honestly, keep the grid going
            record.update(
                {
                    "error": f"{type(exc).__name__}: {exc}"[:800],
                    "prompt_tokens": 0,
                    "completion_tokens": 0,
                    "answer": None,
                    "correct": False,
                    "json_ok": False,
                }
            )
            return record
        answer, json_ok = parse_answer(res["text"])
        correct = verify(answer, task.gold, task.verifier)
        answer_kind = None
        if task.family == "counterfactual":
            item = ITEMS[int(task.meta.get("item_index") or 0) % len(ITEMS)]
            answer_kind = classify(answer, item)
        record.update(
            {
                "prompt_tokens": res["prompt_tokens"],
                "completion_tokens": res["completion_tokens"],
                "cached_tokens": res["cached_tokens"],
                "latency_s": round(res["latency_s"], 3),
                "cache_hit": res["cache_hit"],
                "length_bin": 0
                if task.meta.get("condition") == "bare"
                else bin_length(res["prompt_tokens"]),
                "answer": answer,
                "json_ok": json_ok,
                "correct": bool(correct),
                "answer_kind": answer_kind,
                "raw_text": res["text"][:400],
                "evidence": _evidence_excerpt(task),
                "question_tail": task.messages[-1]["content"][-320:],
                "cost_usd": round(
                    cost_usd(res["prompt_tokens"], res["cached_tokens"], res["completion_tokens"]), 6
                ),
            }
        )
        return record

    with ThreadPoolExecutor(max_workers=max(1, concurrency)) as pool:
        futures = {pool.submit(one, t): t for t in tasks}
        try:
            for future in as_completed(futures):
                record = future.result()
                with write_lock:
                    with results_path.open("a") as fh:
                        fh.write(json.dumps(record) + "\n")
                    out[record["task_id"]] = record
                    done += 1
                    if on_result:
                        on_result(record, done, len(tasks))
        except BudgetExceeded:
            for future in futures:
                future.cancel()
            raise
    return [out[t.id] for t in tasks if t.id in out]


def aggregate(records: list[dict], *, model: str = "", base_url: str = "") -> dict:
    grouped: dict[tuple, list[dict]] = {}
    for rec in records:
        key = (
            rec["family"],
            rec.get("variant") or variant_from_id(rec["family"], rec.get("task_id", "")),
            rec["length_bin"] if "length_bin" in rec else bin_length(rec["prompt_tokens"]),
            round(rec["depth"], 4),
        )
        grouped.setdefault(key, []).append(rec)

    cells = []
    for (family, variant, length_bin, depth), rows in sorted(grouped.items()):
        ok = sum(1 for r in rows if r["correct"])
        stats = proportion(ok, len(rows))
        cells.append(
            {
                "family": family,
                "variant": variant,
                "length_bin": length_bin,
                "depth": depth,
                **stats,
                "mean_prompt_tokens": round(
                    sum(r["prompt_tokens"] for r in rows) / max(1, len(rows))
                ),
                "cost_usd": round(sum(r.get("cost_usd", 0) for r in rows), 4),
                "first_ts": min((r.get("ts") or "") for r in rows),
                **(
                    {
                        "followed_document": (
                            sum(1 for r in rows if r.get("answer_kind") == "conflict")
                            / max(1, sum(1 for r in rows if r.get("answer_kind")))
                            if any(r.get("answer_kind") for r in rows)
                            else None
                        ),
                        "from_memory": (
                            sum(1 for r in rows if r.get("answer_kind") == "truth")
                            / max(1, sum(1 for r in rows if r.get("answer_kind")))
                            if any(r.get("answer_kind") for r in rows)
                            else None
                        ),
                        "answer_kind_n": sum(1 for r in rows if r.get("answer_kind")),
                        "group": rows[0].get("group"),
                        "condition": rows[0].get("condition"),
                    }
                    if family == "counterfactual"
                    else {}
                ),
                "failures": [
                    {
                        "task_id": r["task_id"],
                        "answer": r["answer"],
                        "gold": r["gold"],
                        "evidence": r.get("evidence"),
                        "question": r.get("question_tail"),
                    }
                    for r in rows
                    if not r["correct"]
                ][:5],
            }
        )

    by_difficulty = []
    diff_groups: dict[tuple, list[dict]] = {}
    for rec in records:
        if rec.get("error"):
            continue
        if rec["family"] == "multihop":
            diff_groups.setdefault(("k", rec.get("k"), rec.get("length_bin")), []).append(rec)
        elif rec["family"] == "aggregation":
            diff_groups.setdefault(("items", rec.get("items"), rec.get("length_bin")), []).append(rec)
    for (kind, value, length_bin), rows in sorted(diff_groups.items(), key=lambda x: str(x[0])):
        ok = sum(1 for r in rows if r["correct"])
        by_difficulty.append(
            {
                "kind": kind,
                "value": value,
                "length_bin": length_bin,
                **proportion(ok, len(rows)),
            }
        )

    return {
        "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "model": model,
        "base_url": base_url,
        "cells": cells,
        "by_difficulty": by_difficulty,
        "totals": {
            "tasks": len(records),
            "prompt_tokens": sum(r["prompt_tokens"] for r in records),
            "completion_tokens": sum(r["completion_tokens"] for r in records),
            "correct": sum(1 for r in records if r["correct"]),
            "errors": sum(1 for r in records if r.get("error")),
            "cost_usd": round(sum(r.get("cost_usd", 0) for r in records), 4),
        },
    }


def run_cell(
    client: LLMClient,
    cell: dict,
    n: int,
    *,
    concurrency: int = 4,
    results_path: Path = DEFAULT_RESULTS,
    on_result=None,
    template: str = "default",
) -> list[dict]:
    tasks = build_tasks(cell, n, template=template)
    return run_tasks(
        client,
        tasks,
        concurrency=concurrency,
        results_path=results_path,
        on_result=on_result,
    )


def print_cell(cell: dict, records: list[dict]) -> None:
    ok = sum(1 for r in records if r["correct"])
    stats = proportion(ok, len(records))
    toks = sum(r["prompt_tokens"] for r in records)
    print(
        f"{cell['family']:<12} {cell.get('k', cell.get('items', ''))!s:<4} "
        f"d={cell['depth']:.2f} len~{cell['length']//1000:>4}k  "
        f"n={stats['n']:<3} acc={stats['accuracy'] or 0:.2f} "
        f"[{stats['wilson_lo']:.2f},{stats['wilson_hi']:.2f}]  "
        f"prompt_tokens={toks}"
    )
