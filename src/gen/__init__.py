"""Task family registry. One fixed entry point for every probe."""
from __future__ import annotations

from . import aggregation, distractor, instruction, multihop, retrieval, state
from .common import Task, stable_int

FAMILIES = {
    "retrieval": retrieval.generate,
    "multihop": multihop.generate,
    "aggregation": aggregation.generate,
    "state": state.generate,
    "instruction": instruction.generate,
    "distractor": distractor.generate,
}


def generate(family: str, seed: int, length: int, depth: float, **params) -> Task:
    if family not in FAMILIES:
        raise ValueError(f"unknown family {family!r}; have {sorted(FAMILIES)}")
    return FAMILIES[family](seed=seed, length=length, depth=depth, **params)


def cell_seed(family: str, params: dict, length: int, depth: float, index: int) -> int:
    """Deterministic seed for the i-th sample of a grid cell."""
    key = f"{family}:{sorted(params.items())}:{length}:{round(depth, 4)}:{index}"
    return stable_int(key) % 1_000_000
