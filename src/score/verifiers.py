"""Programmatic verifiers. Every generator ships its own ground truth."""
from __future__ import annotations

import json
import re


def parse_answer(text: str):
    """Extract the JSON answer object; fall back to the raw text."""
    if text is None:
        return None, False
    text = text.strip()
    candidates = [text]
    # tolerate code fences and leading prose
    for match in re.finditer(r"\{.*?\}", text, re.S):
        candidates.append(match.group(0))
    for cand in candidates:
        try:
            value = json.loads(cand)
        except Exception:
            continue
        if isinstance(value, dict) and "answer" in value:
            return value["answer"], True
        return value, True
    return text, False


def normalize(value) -> str:
    if value is None:
        return ""
    if isinstance(value, (int, float)):
        return str(value)
    s = str(value).strip().lower()
    s = re.sub(r"\s+", " ", s)
    s = s.strip(" \t\r\n.!,;:'\"")
    return s


def exact(answer, gold) -> bool:
    return normalize(answer) == normalize(gold)


def numeric(answer, gold, tol: float = 0.0) -> bool:
    def parse(value):
        text = str(value).replace(",", "").strip()
        try:
            return float(text)
        except (TypeError, ValueError):
            match = re.search(r"[-+]?\d+(?:\.\d+)?", text)
            return float(match.group(0)) if match else None

    a = parse(answer)
    try:
        g = float(gold)
    except (TypeError, ValueError):
        return False
    return a is not None and abs(a - g) <= tol


def contains(answer, gold) -> bool:
    return normalize(gold) in normalize(answer)


def regex(answer, pattern: str) -> bool:
    return re.search(pattern, str(answer)) is not None


def set_equal(answer, gold) -> bool:
    def as_set(v):
        if isinstance(v, (list, tuple, set)):
            return {normalize(x) for x in v}
        return {normalize(x) for x in re.split(r"[,;]\s*", str(v)) if x.strip()}

    return as_set(answer) == as_set(gold)


def verify(answer, gold, spec: dict) -> bool:
    kind = spec.get("type", "exact")
    if kind == "exact":
        return exact(answer, gold)
    if kind == "numeric":
        return numeric(answer, gold, spec.get("tol", 0.0))
    if kind == "contains":
        return contains(answer, gold)
    if kind == "regex":
        return regex(answer, spec["pattern"])
    if kind == "set":
        return set_equal(answer, gold)
    if kind == "instruction":
        return regex(answer, spec["pattern"]) and contains(answer, spec["value"])
    raise ValueError(f"unknown verifier {kind}")
