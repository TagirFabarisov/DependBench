"""Shared look of the paper's data figures: fonts of the ACM template, sizes for its columns, a small validated palette."""
from pathlib import Path

import matplotlib
from matplotlib import font_manager

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

COLUMN_IN, TEXT_IN = 3.33, 7.0          # acmart sigconf: column width and text width, inches

INK, INK2, MUTED, GRID = "#0b0b0b", "#52514e", "#8a897f", "#e4e3df"
BLUE, ORANGE, AQUA = "#2a78d6", "#eb6834", "#1baf7a"       # categorical slots 1-3 (documented as separable for colour-blind readers)
NEUTRAL = "#8a897f"                                         # the fault-free reference
CRITICAL = "#d03b3b"                                        # reserved for "the thing that should not happen", always with a label
FAULT_BAND = "#f0efec"

for name in ("LinBiolinum_R.otf", "LinBiolinum_RB.otf", "LinBiolinum_RI.otf"):
    path = Path("/usr/local/texlive/2026/texmf-dist/fonts/opentype/public/libertine") / name
    if path.exists():
        font_manager.fontManager.addfont(str(path))
FAMILY = "Linux Biolinum O" if any(f.name == "Linux Biolinum O" for f in font_manager.fontManager.ttflist) else "DejaVu Sans"

plt.rcParams.update({
    "font.family": FAMILY, "font.size": 7.5, "axes.labelsize": 7.5, "axes.titlesize": 7.5, "xtick.labelsize": 7, "ytick.labelsize": 7,
    "legend.fontsize": 7, "pdf.fonttype": 42, "ps.fonttype": 42, "svg.fonttype": "none",
    "axes.edgecolor": MUTED, "axes.linewidth": 0.5, "axes.labelcolor": INK2, "text.color": INK, "xtick.color": INK2, "ytick.color": INK2,
    "xtick.major.width": 0.5, "ytick.major.width": 0.5, "xtick.major.size": 2.5, "ytick.major.size": 2.5,
    "axes.spines.top": False, "axes.spines.right": False, "axes.grid": True, "grid.color": GRID, "grid.linewidth": 0.5, "grid.linestyle": "-",
    "lines.linewidth": 1.1, "lines.solid_capstyle": "round", "figure.dpi": 200, "savefig.dpi": 300, "savefig.bbox": "tight", "savefig.pad_inches": 0.02,
    "legend.frameon": False,
})


def save(fig, stem):
    here = Path(__file__).resolve().parent
    fig.savefig(here / f"{stem}.pdf")
    fig.savefig(here / f"{stem}.png", dpi=220)
    plt.close(fig)
    print(f"written {stem}.pdf and {stem}.png")
