"""State tracking: scattered set / increment / delete updates, ask final state."""
from __future__ import annotations

import random

from .common import assemble, make_task, ntok


def _op_line(ts: str, seq: int, var: str, op: str, arg: str) -> str:
    return (
        f"{ts} node-04 state[312]: seq={seq:04d} op={op} var={var} {arg}\n"
    )


def generate(seed: int, length: int, depth: float, n_ops: int = 60, **_ignored):
    rng = random.Random(seed)
    target = f"slot_{rng.randint(10, 99)}"
    others = []
    while len(others) < 6:
        name = f"slot_{rng.randint(10, 99)}"
        if name != target and name not in others:
            others.append(name)
    names = [target] + others

    state: dict[str, int | None] = {}
    ops: list[tuple[str, str, str]] = []  # (var, op, arg)
    for name in names:
        value = rng.randint(10, 99)
        state[name] = value
        ops.append((name, "set", str(value)))
    for _ in range(n_ops):
        var = target if rng.random() < 0.4 else rng.choice(others)
        choices = ["set", "incr"] if state[var] is not None else ["set"]
        if state[var] is not None:
            choices.append("delete")
        op = rng.choice(choices)
        if op == "set":
            value = rng.randint(10, 99)
            state[var] = value
            ops.append((var, "set", str(value)))
        elif op == "incr":
            delta = rng.randint(1, 9)
            state[var] += delta
            ops.append((var, "incr", str(delta)))
        else:
            state[var] = None
            ops.append((var, "delete", ""))
    # make the target end on something interesting, not the initial set
    if state[target] is not None:
        delta = rng.randint(1, 9)
        state[target] += delta
        ops.append((target, "incr", str(delta)))

    gold = state[target] if state[target] is not None else "deleted"
    insertions = []
    for i, (var, op, arg) in enumerate(ops):
        ts = f"2026-05-01T{10 + i // 3600:02d}:{(i // 60) % 60:02d}:{i % 60:02d}Z"
        pos = min(0.98, max(0.02, depth + (i / max(1, len(ops) - 1) - 0.5) * 0.6))
        insertions.append((pos, _op_line(ts, i, var, op, arg)))

    question = (
        f"Applying every update in the document in order, what is the final value of {target}? "
        f"Answer with the number, or the word deleted."
    )
    overhead = ntok(question) + 200
    context = assemble(rng, "logs", max(1024, length - overhead), insertions)
    verifier = {"type": "numeric"} if isinstance(gold, int) else {"type": "exact"}
    return make_task(
        family="state",
        seed=seed,
        target_length=length,
        depth=depth,
        context=context,
        question=question,
        gold=gold,
        verifier=verifier,
        meta={"target_var": target, "ops": len(ops), "style": "logs"},
        variant=f"ops{n_ops}",
    )
