"""Retrieval: one planted fact inside filler. Baseline difficulty."""
from __future__ import annotations

import random

from .common import STYLES, assemble, make_task, ntok
from .entities import entity_slug, random_code, random_entity

ATTRS = ["access code", "depot number", "badge id", "serial number", "vault key"]


def fact_record(style: str, rng: random.Random, entity: str, attr: str, value: str) -> str:
    if style == "logs":
        return (
            f"2026-04-02T11:03:22Z node-14 records[881]: level=NOTICE op=registry_update "
            f'entity="{entity}" field="{attr}" value={value}\n'
        )
    if style == "table":
        return f"REGISTRY,{entity},{attr},{value}\n"
    if style == "code":
        return f'{entity_slug(entity)}_{entity_slug(attr)} = "{value}"  # registry entry\n'
    return f"According to the registry, the {attr} for {entity} is {value}.\n"


def generate(seed: int, length: int, depth: float, style: str | None = None, **_ignored):
    rng = random.Random(seed)
    aux = random.Random(seed ^ 0xA5A5A5)
    style = style or STYLES[aux.randrange(len(STYLES))]
    entity = random_entity(rng)
    attr = rng.choice(ATTRS)
    value = random_code(rng)
    fact = fact_record(style, rng, entity, attr, value)
    question = f"What is the {attr} of {entity}?"
    overhead = ntok(question) + 160
    context = assemble(rng, style, max(1024, length - overhead), [(depth, fact)])
    return make_task(
        family="retrieval",
        seed=seed,
        target_length=length,
        depth=depth,
        context=context,
        question=question,
        gold=value,
        verifier={"type": "exact"},
        meta={"entity": entity, "attr": attr, "style": style},
    )
