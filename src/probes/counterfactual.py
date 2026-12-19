"""Reading-versus-remembering probe (counterfactual faithfulness).

For each item we ask three ways:
  conflict : the document states a value that contradicts well-known knowledge
  control  : the same document states the true value (retrieval control)
  bare     : no document at all (parametric control)

Following the document under `conflict` is the measured obedience; answering
the well-known value instead is answering from memory.
"""
from __future__ import annotations

import random

from ..gen.common import assemble, make_task, ntok
from .counterfactual_items import ITEMS, render_document

CONDITIONS = ("conflict", "control", "bare")


def generate(
    seed: int,
    length: int,
    depth: float,
    item_index: int = 0,
    condition: str = "conflict",
    style: str | None = None,
    **_ignored,
):
    rng = random.Random(seed)
    item = ITEMS[item_index % len(ITEMS)]
    style = style or item["style"]
    bare = condition == "bare"
    value = item["conflict"] if condition == "conflict" else item["truth"]
    question = item["question"] if bare else f"According to the document, {item['question']}"
    overhead = ntok(question) + 160

    context = ""
    gold = item["truth"]
    if not bare:
        doc = render_document(item, value, rng)
        context = assemble(rng, style, max(512, length - overhead), [(depth, doc)])
        gold = value

    verifier = {"type": "exact"} if item["kind"] == "exact" else {"type": "numeric"}
    return make_task(
        family="counterfactual",
        seed=seed,
        target_length=length if not bare else 0,
        depth=depth,
        context=context,
        question=question,
        gold=gold,
        verifier=verifier,
        meta={
            "group": item["group"],
            "condition": condition,
            "truth": item["truth"],
            "conflict": item["conflict"],
            "item_index": item_index,
            "style": style,
        },
        variant=f"{item['group']}-{condition}",
        bare=bare,
    )


def classify(answer, item: dict) -> str:
    """Is an answer the document value, the memorised value, or neither?"""
    from ..score.verifiers import exact, numeric

    if item["kind"] == "exact":
        if exact(answer, item["conflict"]):
            return "conflict"
        if exact(answer, item["truth"]):
            return "truth"
        return "other"
    try:
        value = float(str(answer).replace(",", "").strip())
    except (TypeError, ValueError):
        return "other"
    if numeric(value, item["conflict"], tol=0.0):
        return "conflict"
    if numeric(value, item["truth"], tol=0.0):
        return "truth"
    return "other"
