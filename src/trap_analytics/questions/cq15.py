import numpy as np
import pandas as pd

from ..answer import Answer, CannotAnswer
from ..charts import chart, reference
from ..data import nightly_catch, one_hour_note, steady_traps
from ..plotting import BLUE, INK

EDGES = [0, 1, 2, 4, 7, 15, np.inf]
NAMES = ["Less than 1", "1 to 2", "2 to 4", "4 to 7", "7 to 15", "15 or more"]


def outlook(nights: pd.DataFrame, level: float, look_back: int, look_ahead: int) -> pd.DataFrame:
    """For every trap and night: the recent average, and whether a high catch followed.

    One of the nights ahead may be missing.
    """
    recent = nights.rolling(look_back, min_periods=look_back).mean()
    ahead = nights[::-1].rolling(look_ahead, min_periods=look_ahead - 1).max()[::-1].shift(-1)
    cases = pd.DataFrame({"Recent": recent.stack(), "Highest ahead": ahead.stack()}).dropna()
    return cases.assign(Followed=(cases["Highest ahead"] >= level).astype(float))


def answer(
    data: pd.DataFrame, level: float = 7, look_back: int = 3, look_ahead: int = 5, seed: int = 0
) -> Answer:
    nights = steady_traps(nightly_catch(data), min_nights=14, min_catch=0)
    cases = outlook(nights, level, look_back, look_ahead)
    if cases.empty or cases["Followed"].nunique() < 2:
        raise CannotAnswer("There are too few complete nights to tell warnings from quiet spells.")
    cases["Band"] = pd.cut(cases["Recent"], EDGES, right=False, labels=NAMES)

    # Nights of one trap are alike, so the range comes from redrawing whole traps.
    trap = cases.index.get_level_values("Name")
    per_trap = cases.groupby([trap, "Band"], observed=False)["Followed"].agg(["sum", "size"])
    followed = per_trap["sum"].unstack().to_numpy()
    size = per_trap["size"].unstack().to_numpy()
    draws = np.random.default_rng(seed).integers(0, len(size), (500, len(size)))
    with np.errstate(invalid="ignore"):
        redrawn = followed[draws].sum(axis=1) / size[draws].sum(axis=1)
    table = pd.DataFrame(
        {
            f"Average of the last {look_back} nights": NAMES,
            "Chance (%)": 100 * followed.sum(axis=0) / np.maximum(size.sum(axis=0), 1),
            "From (%)": 100 * np.nanpercentile(redrawn, 5, axis=0),
            "To (%)": 100 * np.nanpercentile(redrawn, 95, axis=0),
            "Cases": size.sum(axis=0),
        }
    )
    table = table[table["Cases"] >= 30].reset_index(drop=True)
    if len(table) < 2:
        raise CannotAnswer("There are too few complete nights to tell warnings from quiet spells.")

    figure = chart("Chance (%)", 320, zoom=False)
    names, chance = table.iloc[:, 0], table["Chance (%)"]
    figure.add_bar(
        x=names, y=chance, width=0.5, marker={"color": BLUE, "cornerradius": 4}, name="",
        error_y={"type": "data", "array": table["To (%)"] - chance,
                 "arrayminus": chance - table["From (%)"], "color": INK, "thickness": 1.2,
                 "width": 5},
        customdata=table[["From (%)", "To (%)", "Cases"]],
        hovertemplate="<b>%{y:.0f}%</b><br>90% range %{customdata[0]:.0f} to %{customdata[1]:.0f}%"
        "<br>%{customdata[2]:,} cases<extra></extra>",
    )  # fmt: skip
    for name, value, highest in zip(names, chance, table["To (%)"]):
        figure.add_annotation(
            x=name,
            y=highest,
            text=f"{value:.0f}%",
            yshift=12,
            showarrow=False,
            font={"size": 13},
            bgcolor="#ffffff",
            borderpad=1,
        )
    average = 100 * cases["Followed"].mean()
    reference(figure, average, f"All nights: {average:.0f}%")
    figure.update_yaxes(range=[0, 110], tickvals=[0, 20, 40, 60, 80, 100])
    figure.update_xaxes(
        title_text=f"Average catch of the last {look_back} nights (moths per night)",
        type="category", showspikes=False,
    )  # fmt: skip

    lead = level_rule(cases, 2)
    quiet, busy = table.iloc[0], table.iloc[-1]
    warns = busy["From (%)"] > quiet["To (%)"]
    low = "below 1 moth" if quiet.iloc[0] == NAMES[0] else f"of {quiet.iloc[0].lower()} moths"
    steps = "The chance rises with every step, to" if chance.is_monotonic_increasing else "It was"
    return Answer(
        f"{'Yes' if warns else 'Not clearly'}. After {look_back} nights with an average {low}, a "
        f"night with {level:g} or "
        f"more followed within {look_ahead} nights in {quiet['Chance (%)']:.0f}% of the cases. "
        f"{steps} {busy['Chance (%)']:.0f}% after an average of "
        f"{busy.iloc[0].lower()}.",
        [
            f"Taken over all nights, the chance was {cases['Followed'].mean():.0%}. That is what "
            "to compare the bars with.",
            f"A rule to go scouting once the average reaches 2 would have come before "
            f"{lead['caught']:.0%} of the high catches, and {lead['false']:.0%} of its warnings "
            "would have been false.",
            "The thin lines show the 90% range when whole traps are redrawn at random. The chances "
            "describe this season; another season or region can differ.",
            *one_hour_note(data),
        ],
        tables={f"Chance of {level:g} or more within {look_ahead} nights": table},
        figures={
            f"Chance of a night with {level:g} or more moths within the next {look_ahead} "
            "nights": figure
        },
    )


def level_rule(cases: pd.DataFrame, average: float) -> dict:
    """How well "warn when the recent average reaches this" would have worked."""
    warned, followed = cases["Recent"] >= average, cases["Followed"] == 1
    return {"caught": warned[followed].mean(), "false": 1 - followed[warned].mean()}
