"""Minimal evidence probe: bisect the context while the answer stays correct.

For a task that is solved at full length, drop the half of the context that does
not contain the evidence and ask again. The smallest window that still answers
correctly estimates how much context the model actually needed.
"""
from __future__ import annotations

import json
from pathlib import Path

from ..gen.common import ENC
from ..llm import LLMClient
from ..score.verifiers import parse_answer, verify


def _split_document(messages: list[dict]) -> tuple[str, str, str]:
    user = messages[-1]["content"]
    start = user.index("<document>\n") + len("<document>\n")
    end = user.index("\n</document>")
    return user[:start], user[start:end], user[end:]


def evidence_span(task) -> tuple[float, float]:
    """Depth range that must survive trimming, as fractions of the context."""
    margin = 0.012
    lo = max(0.0, task.depth - margin)
    hi = min(1.0, task.depth + margin)
    if task.family == "multihop":
        hi = 0.97  # the chain runs from the first hop to the final record
    return lo, hi


def bisect_task(
    client: LLMClient,
    task,
    *,
    min_tokens: int = 4000,
    max_steps: int = 8,
    results_path: Path | None = None,
) -> dict:
    prefix, context, suffix = _split_document(task.messages)
    tokens = ENC.encode(context)
    total = len(tokens)
    lo_frac, hi_frac = evidence_span(task)
    window = [0, total]
    best = total
    history = []
    for step in range(max_steps):
        mid = (window[0] + window[1]) // 2
        ev_lo, ev_hi = lo_frac * total, hi_frac * total
        if ev_hi < mid:
            new = [window[0], mid]
        elif ev_lo > mid:
            new = [mid, window[1]]
        else:
            break  # the midpoint falls inside the evidence; cannot halve safely
        if new[1] - new[0] < min_tokens:
            break
        trimmed = ENC.decode(tokens[new[0] : new[1]])
        messages = [task.messages[0], {"role": "user", "content": prefix + trimmed + suffix}]
        res = client.chat(
            messages,
            task_id=f"{task.id}-bisect{step}",
            family=f"{task.family}-bisect",
            prompt_cache_key=f"{task.id}-bisect",
        )
        answer, _ = parse_answer(res["text"])
        ok = verify(answer, task.gold, task.verifier)
        history.append(
            {
                "step": step,
                "window_tokens": new[1] - new[0],
                "prompt_tokens": res["prompt_tokens"],
                "correct": bool(ok),
                "answer": answer,
            }
        )
        if not ok:
            break
        window = new
        best = new[1] - new[0]

    result = {
        "task_id": task.id,
        "family": task.family,
        "depth": task.depth,
        "full_context_tokens": total,
        "smallest_sufficient_tokens": best,
        "ratio": round(best / max(1, total), 4),
        "steps": history,
    }
    if results_path:
        results_path = Path(results_path)
        results_path.parent.mkdir(parents=True, exist_ok=True)
        with results_path.open("a") as fh:
            fh.write(json.dumps(result) + "\n")
    return result
