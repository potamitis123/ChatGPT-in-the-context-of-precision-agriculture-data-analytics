import numpy as np
import pandas as pd

from ..answer import Answer, CannotAnswer
from ..charts import chart, dot
from ..data import distances_km, nightly_catch, one_hour_note, steady_traps, trap_locations
from ..plotting import BLUE, ORANGE
from .cq10 import region_of
from .cq14 import on_alert

BANDS = [0, 1, 2, 5, 10, 20, 50, 100]


def agreement(nights: pd.DataFrame, distance: np.ndarray, level: float) -> pd.DataFrame:
    """How often two traps are on alert on the same night, by the distance between them."""
    alert = on_alert(nights, level)
    known, active = alert.notna().to_numpy(float), (alert == 1).to_numpy(float)
    both = active.T @ active
    active_known = active.T @ known  # nights on which the row trap is on alert, both reporting
    quiet_active = (known - active).T @ active
    quiet_known = (known - active).T @ known

    reported = nights.notna().to_numpy(float)
    shared = reported.T @ reported
    with np.errstate(divide="ignore", invalid="ignore"):
        # Average of the row trap over the nights it shares with the column trap.
        average = (nights.fillna(0).to_numpy(float).T @ reported) / shared
        ratio = np.exp(np.abs(np.log1p(average) - np.log1p(average.T)))
    rows = []
    for near, far in zip(BANDS, BANDS[1:]):
        pair = (distance > near if near else distance >= 0) & (distance <= far) & (shared >= 20)
        np.fill_diagonal(pair, False)
        if pair.sum() < 10 or not active_known[pair].sum() or not quiet_known[pair].sum():
            continue
        rows.append(
            {
                "Distance (km)": f"{near} to {far}",
                "Other on alert when this one is (%)": 100
                * both[pair].sum()
                / active_known[pair].sum(),
                "Other on alert when this one is not (%)": 100
                * quiet_active[pair].sum()
                / quiet_known[pair].sum(),
                "Typical ratio of average catch": np.median(ratio[pair]),
                "Pairs": int(pair.sum() / 2),
            }
        )
    return pd.DataFrame(rows)


def error_with(nights: pd.DataFrame, sizes=(1, 2, 3, 5, 10, 20, 30), draws=300, seed=0):
    """Typical distance (%) between the average of a few random traps and that of all traps."""
    nights = nights[nights.count(axis=1) >= 0.6 * nights.shape[1]]
    everyone = nights.mean(axis=1)
    random = np.random.default_rng(seed)
    table = {}
    for size in sizes:
        errors = [
            ((nights.iloc[:, random.integers(0, nights.shape[1], size)].mean(axis=1) - everyone)
             .abs() / everyone).median()
            for _ in range(draws)
        ]  # fmt: skip
        table[size] = 100 * np.nanmedian(errors)
    return pd.Series(table, name="Typically off by (%)").rename_axis("Traps used")


def _distance(row: pd.Series) -> str:
    near, far = row["Distance (km)"].split(" to ")
    return f"{near} to {far} km" if near != "0" else f"up to {far} km"


def answer(data: pd.DataFrame, level: float = 7) -> Answer:
    nights = steady_traps(nightly_catch(data))
    places = trap_locations(data).drop_duplicates("Name").set_index("Name").loc[nights.columns]
    table = agreement(nights, distances_km(places, places), level) if len(places) > 1 else []
    if not len(table):
        raise CannotAnswer("Too few traps ran near each other to compare them.")

    same, other, ratio = table.columns[1:4]
    figure = chart("Other trap on alert (%)", 320, legend=True, zoom=False)
    for column, color, label, side in [
        (same, ORANGE, "when this trap is on alert", "top center"),
        (other, BLUE, "when this trap is not on alert", "bottom center"),
    ]:
        figure.add_scatter(
            x=table["Distance (km)"], y=table[column], mode="lines+markers+text", name=label,
            line={"color": color, "width": 2}, marker=dot(color, 10), textposition=side,
            text=[f"{value:.0f}%" for value in table[column]], textfont={"size": 12},
            customdata=table["Pairs"],
            hovertemplate="<b>%{y:.0f}%</b> (%{customdata:,} pairs of traps)",
        )  # fmt: skip
    figure.update_yaxes(range=[0, 100])
    figure.update_xaxes(title_text="Distance between the two traps (km)", type="category")
    figures = {"How often another trap is on alert on the same night, by distance": figure}
    tables = {"Agreement by distance": table}

    closest, farthest = table.iloc[0], table.iloc[-1]
    verdict = next(
        word for limit, word in [(85, "Largely"), (45, "Only partly"), (0, "Hardly")]
        if closest[same] >= limit
    )  # fmt: skip
    if closest[same] < closest[other] + 3:
        verdict = "No"
    text = (
        f"{verdict}. When one trap is on alert, one {_distance(closest)} away is too in "
        f"{closest[same]:.0f}% of the cases, against {closest[other]:.0f}% when the first is not. "
        f"Their average catches typically differ by a factor of {closest[ratio]:.1f}."
    )
    notes = [
        f"On alert means at least {level:g} moths on two nights in a row, as in CQ14.",
        f"Traps {farthest.iloc[0]} km apart still agree more than by chance "
        f"({farthest[same]:.0f}% against {farthest[other]:.0f}%), because the season is the same "
        "for all. Only what lies above that is local."
        if farthest[same] > farthest[other] + 3
        else f"Traps {farthest.iloc[0]} km apart tell nothing about each other.",
    ]

    notes += one_hour_note(data)
    if closest["Pairs"] < 20:
        notes.append(
            f"Only {closest['Pairs']} pairs of traps stand {_distance(closest)} apart, so their "
            "figures are rough."
        )

    region = region_of(places)
    size = region.value_counts()
    if len(size) and size.iloc[0] >= 20:
        name = size.index[0]
        errors = error_with(nights.loc[:, region == name])
        figure = chart("Typically off by (%)", 280, zoom=False)
        figure.add_scatter(
            x=errors.index, y=errors, mode="lines+markers+text", name="", showlegend=False,
            line={"color": BLUE, "width": 2}, marker=dot(BLUE, 10), textfont={"size": 12},
            text=[f"{value:.0f}%" for value in errors], cliponaxis=False,
            textposition=["top right"] * (len(errors) - 1) + ["top center"],
            hovertemplate="<b>%{y:.0f}%</b> off with %{x} traps<extra></extra>",
        )  # fmt: skip
        figure.update_yaxes(range=[0, errors.max() * 1.15])
        figure.update_xaxes(title_text="Number of traps, picked at random", range=[0, 32])
        about = (
            f"For each night, the average catch of a few traps picked at random is compared with "
            f"the average of all {size.iloc[0]} regular traps in {name}. The plot shows the "
            "typical difference over 300 random picks. For example, 8 moths instead of 10 is "
            "20% off."
        )
        figure.update_layout(hovermode="closest", meta=figure.layout.meta | {"about": about})
        title = f"How far off is the {name} average if you use only a few traps?"
        figures[title] = figure
        tables[f"{name} average with only a few traps"] = errors.reset_index()
        text += (
            f" For the average of a whole region, 10 random traps in {name} are typically "
            f"{errors[10]:.0f}% off, and 30 traps {errors[30]:.0f}%."
        )
    return Answer(text, notes, tables=tables, figures=figures)
