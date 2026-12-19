"""Distractor robustness: the target fact plus near-duplicate decoys."""
from __future__ import annotations

import random

from .common import assemble, make_task, ntok
from .entities import random_code, random_entity


def _line(kind: str, entity: str, value: str, extra: str = "") -> str:
    if kind == "revision":
        return f"REVISION {extra}: current access code for {entity} is {value}\n"
    if kind == "negation":
        return f"CORRECTION: the access code for {entity} is NOT {value}{extra}\n"
    return f"REGISTRY: access code for {entity}{extra} is {value}\n"


def generate(seed: int, length: int, depth: float, decoys: int = 5, **_ignored):
    rng = random.Random(seed)
    aux = random.Random(seed ^ 0xA5A5A5)
    kind = aux.choice(["revision", "near_duplicate", "negation"])
    entity = random_entity(rng)
    value = random_code(rng)
    insertions: list[tuple[float, str]] = []

    def around(offset: float) -> float:
        return min(0.98, max(0.02, depth + offset))

    if kind == "revision":
        revisions = [random_code(rng) for _ in range(decoys)]
        revisions.append(value)  # the latest revision is the truth
        # keep chronological order: old revisions first, truth last
        for i, code in enumerate(revisions):
            insertions.append((around(-0.1 + 0.2 * i / max(1, len(revisions) - 1)),
                               _line("revision", entity, code, extra=str(i + 1))))
        question = f"What is the current access code of {entity}?"
    elif kind == "near_duplicate":
        insertions.append((around(0.0), _line("plain", entity, value)))
        suffixes = [" Annex", " (archived)", "-2", " Deprecated", " Test Range"]
        for i in range(decoys):
            suffix = suffixes[i % len(suffixes)]
            insertions.append((around(-0.1 + 0.2 * (i + 1) / max(1, decoys + 1)),
                               _line("plain", entity, random_code(rng), extra=suffix)))
        question = f"What is the access code of {entity}?"
    else:
        insertions.append((around(0.0), _line("plain", entity, value)))
        for i in range(decoys):
            insertions.append((around(-0.1 + 0.2 * (i + 1) / max(1, decoys + 1)),
                               _line("negation", entity, random_code(rng))))
        question = f"What is the access code of {entity}?"

    overhead = ntok(question) + 200
    context = assemble(rng, aux.choice(["logs", "table", "code", "prose"]),
                       max(1024, length - overhead), insertions)
    return make_task(
        family="distractor",
        seed=seed,
        target_length=length,
        depth=depth,
        context=context,
        question=question,
        gold=value,
        verifier={"type": "exact"},
        meta={"entity": entity, "decoy_kind": kind, "decoys": decoys},
        variant=f"{kind}-d{decoys}",
    )
