"""Static PNG heatmaps from eval/atlas.json (dark, legible at 1080p)."""
from __future__ import annotations

import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402

BG = "#0b0e14"
FG = "#e6e6e6"
GRID = "#2a2f3a"
ACCENT = "#e8c547"


def _short_len(n: int) -> str:
    return f"{n // 1_000_000}M" if n >= 1_000_000 else f"{n // 1000}k"


def _grid_for(cells: list[dict], family: str, variant: str | None = None) -> tuple:
    rows = [c for c in cells if c["family"] == family and (variant is None or c["variant"] == variant)]
    lengths = sorted({c["length_bin"] for c in rows})
    depths = sorted({c["depth"] for c in rows})
    acc = np.full((len(depths), len(lengths)), np.nan)
    ns = np.zeros_like(acc, dtype=int)
    for c in rows:
        i = depths.index(c["depth"])
        j = lengths.index(c["length_bin"])
        acc[i, j] = c["accuracy"] if c["accuracy"] is not None else np.nan
        ns[i, j] = c["n"]
    return lengths, depths, acc, ns


def heatmap(cells: list[dict], family: str, out: Path, variant: str | None = None, title: str | None = None) -> Path | None:
    lengths, depths, acc, ns = _grid_for(cells, family, variant)
    if not lengths:
        return None
    fig, ax = plt.subplots(figsize=(max(4.5, 1.5 * len(lengths) + 2), max(3, 1.0 * len(depths) + 1.6)))
    fig.patch.set_facecolor(BG)
    ax.set_facecolor(BG)
    cmap = matplotlib.colormaps["magma"]
    masked = np.ma.masked_invalid(acc)
    im = ax.imshow(masked, vmin=0, vmax=1, cmap=cmap, aspect="auto")
    ax.set_xticks(range(len(lengths)), [_short_len(x) for x in lengths], color=FG)
    ax.set_yticks(range(len(depths)), [f"{int(round(d * 100))}%" for d in depths], color=FG)
    ax.set_xlabel("prompt tokens (API-reported)", color=FG)
    ax.set_ylabel("evidence depth", color=FG)
    ax.set_title(title or f"{family}{' ' + variant if variant else ''}  accuracy", color=FG, loc="left", fontsize=11)
    for spine in ax.spines.values():
        spine.set_color(GRID)
    ax.tick_params(colors=FG)
    for i in range(acc.shape[0]):
        for j in range(acc.shape[1]):
            if np.isnan(acc[i, j]):
                continue
            val = acc[i, j]
            colour = "#111" if val > 0.55 else FG
            ax.text(
                j, i, f"{val * 100:.0f}%\nn={ns[i, j]}", ha="center", va="center",
                color=colour, fontsize=8.5, fontweight="bold",
            )
    cbar = fig.colorbar(im, ax=ax, fraction=0.046, pad=0.03)
    cbar.ax.yaxis.set_tick_params(color=FG)
    plt.setp(cbar.ax.get_yticklabels(), color=FG)
    cbar.outline.set_edgecolor(GRID)
    fig.tight_layout()
    out.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out, dpi=150, facecolor=BG)
    plt.close(fig)
    return out


def overview(atlas: dict, out: Path) -> Path:
    cells = atlas.get("cells", [])
    families = sorted({c["family"] for c in cells})
    fig, axes = plt.subplots(1, len(families), figsize=(4.2 * len(families), 3.6), squeeze=False)
    fig.patch.set_facecolor(BG)
    for ax, family in zip(axes[0], families):
        lengths, depths, acc, ns = _grid_for(cells, family)
        ax.set_facecolor(BG)
        im = ax.imshow(np.ma.masked_invalid(acc), vmin=0, vmax=1, cmap="magma", aspect="auto")
        ax.set_xticks(range(len(lengths)), [_short_len(x) for x in lengths], color=FG, fontsize=8)
        ax.set_yticks(range(len(depths)), [f"{int(round(d * 100))}%" for d in depths], color=FG, fontsize=8)
        ax.set_title(family, color=FG, fontsize=11, loc="left")
        for spine in ax.spines.values():
            spine.set_color(GRID)
        ax.tick_params(colors=FG)
        for i in range(acc.shape[0]):
            for j in range(acc.shape[1]):
                if np.isnan(acc[i, j]):
                    continue
                val = acc[i, j]
                ax.text(j, i, f"{val * 100:.0f}%", ha="center", va="center",
                        color="#111" if val > 0.55 else FG, fontsize=8, fontweight="bold")
    fig.suptitle("Blindspot atlas - accuracy by prompt length and evidence depth", color=FG, x=0.02, ha="left")
    fig.tight_layout()
    out.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out, dpi=160, facecolor=BG)
    plt.close(fig)
    return out


def diff_heatmap(diff: dict, out: Path) -> Path:
    rows = [r for r in diff["rows"] if "delta" in r]
    fig, ax = plt.subplots(figsize=(8, 4))
    fig.patch.set_facecolor(BG)
    ax.set_facecolor(BG)
    labels = [f"{r['family']} {r['variant']}".strip() for r in rows]
    deltas = [r["delta"] for r in rows]
    colours = [ACCENT if r["significant"] else "#555b66" for r in rows]
    ax.barh(range(len(rows)), deltas, color=colours)
    ax.axvline(0, color=FG, lw=0.8)
    ax.set_yticks(range(len(rows)), labels, color=FG, fontsize=7)
    ax.set_xlabel("accuracy delta (B - A)", color=FG)
    ax.set_title("Blindspot regression diff", color=FG, loc="left")
    ax.tick_params(colors=FG)
    for spine in ax.spines.values():
        spine.set_color(GRID)
    fig.tight_layout()
    out.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out, dpi=150, facecolor=BG)
    plt.close(fig)
    return out


def write_all(atlas_path: Path, outdir: Path) -> list[Path]:
    atlas = json.loads(Path(atlas_path).read_text())
    written = []
    families = sorted({c["family"] for c in atlas.get("cells", [])})
    variants = sorted({c["variant"] for c in atlas.get("cells", []) if c["variant"]})
    for family in families:
        p = heatmap(atlas["cells"], family, outdir / f"heatmap-{family}.png")
        if p:
            written.append(p)
    for variant in variants:
        family = next(c["family"] for c in atlas["cells"] if c["variant"] == variant)
        p = heatmap(atlas["cells"], family, outdir / f"heatmap-{family}-{variant}.png", variant=variant)
        if p:
            written.append(p)
    written.append(overview(atlas, outdir / "atlas-overview.png"))
    return written
