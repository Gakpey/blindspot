"""Aggregation: count or sum events matching a predicate, spread through logs."""
from __future__ import annotations

import random

from .common import assemble, make_task, ntok


def _log(host: str, status: int, nbytes: int, rng: random.Random) -> str:
    return (
        f"2026-0{rng.randint(1, 5)}-{rng.randint(10, 28)}T{rng.randint(0, 23):02d}:{rng.randint(0, 59):02d}:{rng.randint(0, 59):02d}.{rng.randint(0, 999):03d}Z "
        f"node-{rng.randint(1, 39):02d} ingest-worker[{rng.randint(1000, 9999)}]: level=INFO "
        f"host={host} status={status} bytes={nbytes} path=/v1/events ms={rng.randint(2, 900)}\n"
    )


def generate(
    seed: int,
    length: int,
    depth: float,
    items: int = 20,
    mode: str | None = None,
    **_ignored,
):
    rng = random.Random(seed)
    aux = random.Random(seed ^ 0xA5A5A5)
    mode = mode or aux.choice(["count", "sum"])
    host = f"FLUX-{rng.randint(10, 99):02d}"
    m = items

    matching_bytes = [rng.randint(100, 9000) for _ in range(m)]
    insertions: list[tuple[float, str]] = []

    span = 0.5
    start = max(0.02, min(0.48, depth - span / 2))
    end = min(0.98, start + span)
    positions = [start + (end - start) * (j / max(1, m - 1)) for j in range(m)]
    for pos, nbytes in zip(positions, matching_bytes):
        insertions.append((pos, _log(host, 500, nbytes, rng)))

    # near-miss decoys: right host wrong status, right status wrong host
    for _ in range(min(30, max(6, m // 3))):
        pos = rng.uniform(0.02, 0.98)
        if rng.random() < 0.5:
            insertions.append((pos, _log(host, rng.choice([429, 502, 503]), rng.randint(100, 9000), rng)))
        else:
            other = host
            while other == host:
                other = f"FLUX-{rng.randint(10, 99):02d}"
            insertions.append((pos, _log(other, 500, rng.randint(100, 9000), rng)))

    if mode == "count":
        question = f'How many log lines in the document are from host {host} with status 500?'
        gold = m
    else:
        question = (
            f'What is the sum of the bytes field over every log line from host {host} '
            f"with status 500? Answer with the number only."
        )
        gold = sum(matching_bytes)
    overhead = ntok(question) + 200
    context = assemble(rng, "logs", max(1024, length - overhead), insertions)
    return make_task(
        family="aggregation",
        seed=seed,
        target_length=length,
        depth=depth,
        context=context,
        question=question,
        gold=gold,
        verifier={"type": "numeric"},
        meta={"items": m, "mode": mode, "host": host, "bytes": matching_bytes},
        variant=f"m{m}-{mode}",
    )
