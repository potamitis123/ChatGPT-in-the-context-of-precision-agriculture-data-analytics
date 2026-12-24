import numpy as np
import pandas as pd
from matplotlib.colors import to_hex
from matplotlib.path import Path

from ..answer import Answer, CannotAnswer
from ..charts import color_bar
from ..data import GREECE
from ..interactive import (
    GREEK_CITIES,
    add_cities,
    base_map,
    borders,
    mercator,
    outline,
    plotly_scale,
)
from ..plotting import BLUES, INK
from .cq2 import LIMITS


def region_of(traps: pd.DataFrame) -> pd.Series:
    """The Greek region around each trap; a trap just off the simplified coast gets the nearest."""
    points = traps[["Long", "Lat"]].to_numpy()
    region = pd.Series(None, index=traps.index, dtype=object)
    nearest = pd.Series(np.inf, index=traps.index)
    for name, rings in borders()["greek_regions"].items():
        for ring in rings:
            inside = Path(ring).contains_points(points)
            region[inside], nearest[inside] = name, 0
            gap = np.hypot(*(points[:, None] - np.array(ring)[None]).transpose(2, 0, 1)).min(axis=1)
            closer = (gap < nearest) & (gap < 0.1)
            region[closer], nearest[closer] = name, gap[closer]
    return region


def answer(data: pd.DataFrame) -> Answer:
    traps = GREECE.select(data).groupby(["Name", "Lat", "Long"])["Counts"].sum().reset_index()
    traps["Region"] = region_of(traps)
    traps = traps.dropna(subset="Region")
    if traps.empty:
        raise CannotAnswer("No trap in this dataset is in Greece.")
    if not traps["Counts"].any():
        raise CannotAnswer("No Greek trap in this dataset caught an insect.")

    regions = traps.groupby("Region")["Counts"].agg(["sum", "size"])
    regions = regions.set_axis(["Insects", "Traps"], axis=1).sort_values("Insects", ascending=False)
    regions["Insects per trap"] = regions["Insects"] / regions["Traps"]

    # Totals differ a thousandfold, so the colour follows their logarithm.
    level = np.log10(regions["Insects"] + 1)
    top = max(level.max(), 1)
    figure = base_map((34.7, 41.9), (19.3, 28.5), LIMITS)
    for name, rings in borders()["greek_regions"].items():
        known = name in regions.index
        label = (
            f"<b>{regions['Insects'][name]:,} insects</b><br>{name}, {regions['Traps'][name]} "
            f"trap{'s' if regions['Traps'][name] > 1 else ''}"
            if known
            else f"<b>No traps</b><br>{name}"
        )
        figure.add_scatter(
            **outline(rings), hoveron="fills", text=label, hoverinfo="text",
            fillcolor=to_hex(BLUES(level[name] / top)) if known else "#ececec",
            line={"color": "#7f8790", "width": 0.8},
        )  # fmt: skip
    ticks = list(range(int(top) + 1))
    names = ["0", *(f"{10**tick:,}" for tick in ticks[1:])]
    if top - ticks[-1] > 0.3:
        ticks.append(top)
        names.append(f"{regions['Insects'].max():,}")
    figure.add_scatter(
        x=traps["Long"], y=mercator(traps["Lat"]), mode="markers", hoverinfo="skip",
        marker={"color": INK, "size": 5, "line": {"color": "#ffffff", "width": 0.8}},
    )  # fmt: skip
    # Without data, only for the colour bar.
    figure.add_scatter(
        x=[None], y=[None], mode="markers", hoverinfo="skip",
        marker={
            "color": [0], "cmin": 0, "cmax": top, "colorscale": plotly_scale(BLUES),
            "showscale": True, "colorbar": color_bar("Insects", tickvals=ticks, ticktext=names),
        },
    )  # fmt: skip
    add_cities(figure, GREEK_CITIES)

    first, share = regions.index[0], regions["Insects"].iloc[0] / regions["Insects"].sum()
    per_trap = regions[regions["Traps"] >= 3]["Insects per trap"]
    notes = [
        "The regions are the 13 of Greece plus Mount Athos. Grey means no traps, not no insects.",
    ]
    if len(per_trap) > 1:
        notes.append(
            "A region with more traps catches more. Per trap, among regions with at least three, "
            f"{per_trap.idxmax()} leads with {per_trap.max():,.0f} insects and "
            f"{per_trap.idxmin()} comes last with {per_trap.min():,.0f}."
        )
    return Answer(
        f"{first} catches the most: {regions['Insects'].iloc[0]:,} insects, {share:.0%} of the "
        f"Greek total, in {regions['Traps'].iloc[0]} of the {len(traps)} Greek traps.",
        notes,
        tables={"Catch per region": regions.reset_index()},
        figures={
            "Darker means more insects over the season, in steps of ten; each dot is a trap": figure
        },
    )
