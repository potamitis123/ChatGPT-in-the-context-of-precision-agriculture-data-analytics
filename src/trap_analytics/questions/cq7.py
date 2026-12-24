from itertools import combinations

import pandas as pd
from geopy.distance import geodesic

from ..answer import Answer, CannotAnswer
from ..charts import chart, reference
from ..data import trap_locations
from ..plotting import GRID

LARISSA = (39.6396, 22.4196)


def closest_traps(data: pd.DataFrame, centre: tuple[float, float], size: int) -> pd.DataFrame:
    traps = trap_locations(data)
    traps["Distance (km)"] = [
        geodesic(centre, place).kilometers for place in zip(traps["Lat"], traps["Long"])
    ]
    return traps.nsmallest(size, "Distance (km)", keep="first").reset_index(drop=True)


def hourly_counts(data: pd.DataFrame, traps) -> pd.DataFrame:
    """One column per trap, empty in the hours that a trap did not report."""
    return data[data["Name"].isin(traps)].pivot_table(
        values="Counts", index="Timestamp", columns="Name"
    )


def answer(
    data: pd.DataFrame,
    centre: tuple[float, float] = LARISSA,
    size: int = 3,
    max_lag: int = 24,
    max_km: float = 100,
) -> Answer:
    closest = closest_traps(data, centre, size)
    town = "Larissa" if tuple(centre) == LARISSA else "the given place"
    near = closest["Distance (km)"] <= max_km
    if not near.any():
        km = closest["Distance (km)"].iloc[0]
        raise CannotAnswer(f"No trap is near {town}: the closest one is {km:,.0f} km away.")
    if near.sum() < 2:
        raise CannotAnswer(f"Only one trap stands within {max_km:g} km of {town}.")
    closest = closest[near]
    counts = hourly_counts(data, closest["Name"])

    hourly = counts.asfreq("h")
    lags = range(-max_lag, max_lag + 1)
    by_lag = pd.DataFrame(
        {
            f"{a} and {b}": [hourly[a].corr(hourly[b].shift(-lag)) for lag in lags]
            for a, b in combinations(counts.columns, 2)
        },
        index=lags,
    ).dropna(axis="columns")

    figure = chart("Correlation of the hourly counts", 340, legend=True)
    for pair in by_lag:
        figure.add_scatter(
            x=by_lag.index, y=by_lag[pair], mode="lines", name=pair, line={"width": 2},
            hovertemplate="<b>%{y:.2f}</b>",
        )  # fmt: skip
    reference(figure, 0, "")
    figure.update_layout(legend_title_text="Traps")
    figure.update_xaxes(
        title_text="Hours by which the second trap follows the first", hoverformat="+d",
        tickvals=list(range(-max_lag, max_lag + 1, 6)),
        ticktext=[f"{lag:+} h" if lag else "0" for lag in range(-max_lag, max_lag + 1, 6)],
        showgrid=True, gridcolor=GRID,
    )  # fmt: skip

    matrix = counts.corr()
    names = ", ".join(
        f"{trap} ({km:.1f} km)" for trap, km in zip(closest["Name"], closest["Distance (km)"])
    )
    pairs = "; ".join(f"{pair}: r = {by_lag.loc[0, pair]:.2f}" for pair in by_lag)
    silent = [str(trap) for trap in counts if not counts[trap].any()]
    notes = []
    if len(by_lag.columns):
        notes.append(
            "The correlation is highest when the second trap follows the first by "
            + ", ".join(f"{by_lag[pair].idxmax()} h ({pair})" for pair in by_lag)
            + "."
        )
    if silent:
        notes.append(f"Caught nothing, so has no correlation: {', '.join(silent)}.")
    return Answer(
        f"The closest traps are {names}. "
        f"Correlation of their hourly counts: {pairs or 'none can be calculated'}.",
        notes,
        tables={
            "Closest traps": closest.rename(columns={"Name": "Trap"}),
            "Correlation matrix": matrix.rename_axis(index="Trap", columns=None).reset_index(),
        },
        figures={
            "Cross-correlation; a peak at 0 means the traps are busy at the same time": figure
        },
    )
