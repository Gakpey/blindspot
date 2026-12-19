"""Derive the headline findings from an atlas with statistics attached.

Prints a compact markdown-friendly summary: pooled accuracy per family, the
worst and best cells with Wilson intervals, depth and length effects, difficulty
slopes and the counterfactual obedience gap. Every claim carries n and a CI.
"""
from __future__ import annotations

import json
from pathlib import Path

from ..score.stats import proportion, two_proportion_test


def _fmt(p: dict) -> str:
    if p["accuracy"] is None:
        return "n=0"
    return (
        f"{p['accuracy'] * 100:.0f}% [{p['wilson_lo'] * 100:.0f}, {p['wilson_hi'] * 100:.0f}]"
        f" n={p['n']}"
    )


def _pool(rows: list[dict]) -> dict:
    ok = sum(r["correct"] for r in rows)
    n = sum(r["n"] for r in rows)
    return proportion(ok, n)


def findings(atlas: dict) -> str:
    cells = [c for c in atlas.get("cells", []) if c["family"] != "counterfactual"]
    lines: list[str] = []
    families = sorted({c["family"] for c in cells})

    lines.append("## Per family (pooled across cells)")
    for family in families:
        rows = [c for c in cells if c["family"] == family]
        pooled = proportion(sum(r["correct"] for r in rows), sum(r["n"] for r in rows))
        worst = min(rows, key=lambda c: (c["accuracy"] if c["accuracy"] is not None else 2))
        best = max(rows, key=lambda c: (c["accuracy"] if c["accuracy"] is not None else -1))
        lines.append(
            f"- **{family}**: {_fmt(pooled)} pooled; worst {_fmt(worst)} at "
            f"{worst['length_bin'] // 1000}k/d{int(worst['depth'] * 100)}; best {_fmt(best)} at "
            f"{best['length_bin'] // 1000}k/d{int(best['depth'] * 100)}"
        )

    lines.append("\n## Depth effect (pooled per family, depth 0% vs 100%)")
    for family in families:
        rows = [c for c in cells if c["family"] == family]
        early = _pool([r for r in rows if r["depth"] <= 0.1])
        late = _pool([r for r in rows if r["depth"] >= 0.9])
        test = two_proportion_test(early["correct"], early["n"], late["correct"], late["n"])
        p = f", p={test['p']:.3f}" if test["p"] is not None else ""
        lines.append(f"- {family}: start {_fmt(early)} vs end {_fmt(late)}{p}")

    lines.append("\n## Length effect (pooled per family)")
    for family in families:
        rows = [c for c in cells if c["family"] == family]
        by_len = sorted({c["length_bin"] for c in rows})
        parts = []
        for length in by_len:
            sel = [r for r in rows if r["length_bin"] == length]
            parts.append(f"{length // 1000}k {_fmt(_pool(sel))}")
        lines.append(f"- {family}: " + " · ".join(parts))

    if atlas.get("by_difficulty"):
        lines.append("\n## Difficulty")
        for row in atlas["by_difficulty"]:
            if row["n"] and row.get("length_bin"):
                lines.append(
                    f"- {row['kind']}={row['value']} at {row['length_bin'] // 1000}k: {_fmt(row)}"
                )

    cf = [c for c in atlas.get("cells", []) if c["family"] == "counterfactual"]
    if cf:
        lines.append("\n## Counterfactual (reading vs remembering)")
        for condition in ("conflict", "control", "bare"):
            rows = [c for c in cf if c.get("condition") == condition]
            if not rows:
                continue
            pooled = _pool(rows)
            extra = ""
            if condition == "conflict":
                weighted = [(r.get("from_memory"), r.get("answer_kind_n") or 0) for r in rows]
                denom = sum(w for _, w in weighted)
                memory = sum((m or 0) * w for m, w in weighted) / denom if denom else None
                extra = "" if memory is None else f" · from memory {memory * 100:.0f}% (n={denom})"
            lines.append(f"- {condition}: {_fmt(pooled)}{extra}")
    return "\n".join(lines)


def main(path: str = "eval/atlas.json") -> None:
    atlas = json.loads(Path(path).read_text())
    print(findings(atlas))


if __name__ == "__main__":
    main()
