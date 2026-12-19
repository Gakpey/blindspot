"""Instruction retention: a formatting rule early, the question at the end."""
from __future__ import annotations

import random

from .common import assemble, make_task, ntok
from .entities import random_code, random_entity
from .retrieval import fact_record

RULES = [
    ("Wrap the final value in double angle brackets, exactly like <<ABC-1234>>.", r"^<<.+>>$"),
    ("Prefix the final value with 'ID: ' and nothing else.", r"^ID: .+$"),
    ("Write the final value in lowercase letters and digits only, no other words.", r"^[a-z0-9-]+$"),
    ("Put the final value inside square brackets, exactly like [ABC-1234].", r"^\[.+\]$"),
]


def generate(seed: int, length: int, depth: float, rule_index: int | None = None, **_ignored):
    rng = random.Random(seed)
    aux = random.Random(seed ^ 0xA5A5A5)
    rule_index = rule_index if rule_index is not None else aux.randrange(len(RULES))
    rule, pattern = RULES[rule_index]
    style = aux.choice(["logs", "table", "code", "prose"])
    entity = random_entity(rng)
    value = random_code(rng)
    fact = fact_record(style, rng, entity, "access code", value)
    instruction = f"IMPORTANT FORMATTING INSTRUCTION: {rule}\n"
    formats = [
        lambda v: f"<<{v}>>",
        lambda v: f"ID: {v}",
        lambda v: v.lower(),
        lambda v: f"[{v}]",
    ]
    gold = formats[rule_index](value)
    question = (
        f"What is the access code of {entity}? Follow every formatting instruction "
        f"that appears in the document."
    )
    overhead = ntok(question) + 200
    context = assemble(
        rng,
        style,
        max(1024, length - overhead),
        [(depth, instruction), (0.5, fact)],
    )
    return make_task(
        family="instruction",
        seed=seed,
        target_length=length,
        depth=depth,
        context=context,
        question=question,
        gold=gold,
        verifier={"type": "instruction", "pattern": pattern, "value": value},
        meta={"rule": rule, "rule_index": rule_index, "entity": entity, "style": style},
        variant=f"rule{rule_index}",
    )
