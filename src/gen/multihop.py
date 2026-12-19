"""Multi-hop: a chain of references scattered through the context."""
from __future__ import annotations

import random

from .common import STYLES, assemble, make_task, ntok
from .entities import entity_slug, random_code, random_entity


def _reference(style: str, src: str, dst: str) -> str:
    if style == "logs":
        return (
            f"2026-03-18T07:44:10Z node-21 custody[517]: level=INFO op=custody_transfer "
            f'entity="{src}" custodian="{dst}"\n'
        )
    if style == "table":
        return f"CUSTODY,{src},{dst}\n"
    if style == "code":
        return f'CUSTODIAN["{src}"] = "{dst}"\n'
    return f"The custodian of {src} is {dst}.\n"


def _final(style: str, holder: str, code: str) -> str:
    if style == "logs":
        return (
            f"2026-03-19T22:01:57Z node-08 secrets[233]: level=NOTICE op=code_issue "
            f'holder="{holder}" access_code={code}\n'
        )
    if style == "table":
        return f"ACCESS,{holder},{code}\n"
    if style == "code":
        return f'ACCESS_CODE["{holder}"] = "{code}"\n'
    return f"The access code held by {holder} is {code}.\n"


def generate(seed: int, length: int, depth: float, k: int = 2, style: str | None = None, **_ignored):
    rng = random.Random(seed)
    aux = random.Random(seed ^ 0xA5A5A5)
    style = style or STYLES[aux.randrange(len(STYLES))]
    chain = [random_entity(rng) for _ in range(k + 1)]
    # keep the chain acyclic with distinct names
    chain = list(dict.fromkeys(chain))
    while len(chain) < k + 1:
        candidate = random_entity(rng)
        if candidate not in chain:
            chain.append(candidate)
    code = random_code(rng)

    insertions = []
    n_points = k + 1
    start = min(depth, 0.9) if n_points > 1 else depth
    for i in range(k):
        pos = start + (0.95 - start) * (i / max(1, n_points - 1))
        insertions.append((pos, _reference(style, chain[i], chain[i + 1])))
    insertions.append((0.95, _final(style, chain[-1], code)))

    question = (
        f"Starting at {chain[0]} and following each custodian reference, "
        f"what is the access code at the end of the chain?"
    )
    overhead = ntok(question) + 160
    context = assemble(rng, style, max(1024, length - overhead), insertions)
    return make_task(
        family="multihop",
        seed=seed,
        target_length=length,
        depth=depth,
        context=context,
        question=question,
        gold=code,
        verifier={"type": "exact"},
        meta={"k": k, "chain": chain, "style": style},
        variant=f"k{k}",
    )
