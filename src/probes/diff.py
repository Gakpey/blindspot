"""Regression diff: compare two atlas runs cell by cell."""
from __future__ import annotations

import json
from pathlib import Path

from ..score.stats import two_proportion_test


def _key(cell: dict) -> tuple:
    return (
        cell["family"],
        cell.get("variant") or "",
        int(cell["length_bin"]),
        round(float(cell["depth"]), 4),
    )


def diff_atlases(path_a: Path, path_b: Path) -> dict:
    a = json.loads(Path(path_a).read_text())
    b = json.loads(Path(path_b).read_text())
    cells_a = {_key(c): c for c in a.get("cells", [])}
    cells_b = {_key(c): c for c in b.get("cells", [])}
    keys = sorted(set(cells_a) | set(cells_b))
    rows = []
    for key in keys:
        ca, cb = cells_a.get(key), cells_b.get(key)
        if not ca or not cb:
            rows.append(
                {
                    "family": key[0],
                    "variant": key[1],
                    "length_bin": key[2],
                    "depth": key[3],
                    "only_in": "a" if ca else "b",
                }
            )
            continue
        test = two_proportion_test(ca["correct"], ca["n"], cb["correct"], cb["n"])
        rows.append(
            {
                "family": key[0],
                "variant": key[1],
                "length_bin": key[2],
                "depth": key[3],
                "n_a": ca["n"],
                "acc_a": ca["accuracy"],
                "n_b": cb["n"],
                "acc_b": cb["accuracy"],
                "delta": test["delta"],
                "z": test["z"],
                "p": test["p"],
                "significant": bool(test["p"] is not None and test["p"] < 0.05),
            }
        )
    return {
        "run_a": {"path": str(path_a), "model": a.get("model"), "generated_at": a.get("generated_at")},
        "run_b": {"path": str(path_b), "model": b.get("model"), "generated_at": b.get("generated_at")},
        "rows": rows,
    }


def format_diff(diff: dict) -> str:
    lines = [
        f"diff  A={diff['run_a']['model'] or '?'} ({diff['run_a']['generated_at']})  "
        f"B={diff['run_b']['model'] or '?'} ({diff['run_b']['generated_at']})",
        f"{'family':<12}{'var':<10}{'len':>8}{'depth':>7}{'n':>5}{'A':>7}{'B':>7}{'delta':>8}{'p':>8}",
    ]
    for row in diff["rows"]:
        if row.get("only_in"):
            lines.append(
                f"{row['family']:<12}{row['variant']:<10}{row['length_bin']:>8}{row['depth']:>7.2f}"
                f"  only in {row['only_in']}"
            )
            continue
        lines.append(
            f"{row['family']:<12}{row['variant']:<10}{row['length_bin']:>8}{row['depth']:>7.2f}"
            f"{row['n_a']:>5}{row['acc_a']:>7.2f}{row['acc_b']:>7.2f}{row['delta']:>+8.2f}"
            f"{row['p']:>8.3f}{' *' if row['significant'] else ''}"
        )
    return "\n".join(lines)
