"""Colours for every figure, and the look of the matplotlib plots of audio recordings."""

import matplotlib.pyplot as plt
from matplotlib.colors import LinearSegmentedColormap

BLUE, ORANGE, AQUA = "#257de0", "#f47230", "#00b894"
INK, MUTED, GRID, AXIS = "#191919", "#666666", "#e7e7e7", "#c2c2c2"
FONT = "Segoe UI, system-ui, -apple-system, Helvetica Neue, Arial, sans-serif"

BLUES = LinearSegmentedColormap.from_list(
    "trap_blues", ["#f4f9ff", "#cce3fd", "#84b9f3", "#338ced", "#1b64be", "#0e3d7e"]
)
# For the 3D bars: many hues from dark blue to yellow, always getting lighter.
HEIGHTS = LinearSegmentedColormap.from_list(
    "trap_heights",
    ["#23217a", "#2350c8", "#1387dc", "#0faeb5", "#45c57d", "#a8cc3a", "#f5c022", "#fdf33b"],
)
ORANGES = LinearSegmentedColormap.from_list(
    "trap_oranges", ["#fff7f2", "#fdd9c5", "#f9a677", "#f47230", "#b94a12", "#702a08"]
)

STYLE = {
    "axes.axisbelow": True,
    "axes.edgecolor": GRID,
    "axes.grid": True,
    "axes.labelcolor": MUTED,
    "axes.prop_cycle": plt.cycler(color=[BLUE, ORANGE, AQUA]),
    "axes.spines.right": False,
    "axes.spines.top": False,
    "axes.titlecolor": INK,
    "axes.titlelocation": "left",
    "axes.titlesize": 12,
    "date.autoformatter.day": "%d %b",
    "date.autoformatter.month": "%d %b",
    "font.sans-serif": ["Segoe UI", "Helvetica Neue", "Arial", "DejaVu Sans"],
    "grid.color": GRID,
    "grid.linewidth": 0.8,
    "legend.frameon": False,
    "xtick.color": MUTED,
    "ytick.color": MUTED,
}


plt.rcParams.update(STYLE)


def subplots(*args, **kwargs):
    """`plt.subplots` with a layout that keeps labels from overlapping."""
    return plt.subplots(*args, layout="constrained", **kwargs)
