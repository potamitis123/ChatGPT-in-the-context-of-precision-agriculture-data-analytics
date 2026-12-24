import pandas as pd

from ..answer import Answer, CannotAnswer
from ..charts import chart
from ..data import daily_counts
from ..plotting import AXIS, BLUE, GRID


def average_per_day(data: pd.DataFrame, min_days: int = 7) -> pd.DataFrame:
    averages = (
        daily_counts(data)
        .groupby("Name")["Counts"]
        .agg(["mean", "size"])
        .sort_values("mean", ascending=False)
        .rename(columns={"mean": "Average per day", "size": "Days"})
    )
    return averages[averages["Days"] >= min_days]


def answer(data: pd.DataFrame, top: int = 10) -> Answer:
    averages = average_per_day(data)
    if averages.empty:
        raise CannotAnswer("No trap has 7 days of readings.")
    best = averages.head(top)

    median, leader = averages["Average per day"].median(), best["Average per day"].iloc[0]
    names = [f"Trap {trap}" for trap in best.index]

    figure = chart("Insects per day", 34 * (len(best) + 1), zoom=False)
    figure.add_bar(
        x=[*best["Average per day"], median], y=[*names, "Median trap"], orientation="h",
        width=0.62, marker={"color": [BLUE] * len(best) + ["#a3abb3"], "cornerradius": 4},
        cliponaxis=False, textposition="outside",
        text=[f"{value:.0f}" for value in [*best["Average per day"], median]],
        customdata=[
            *(f"{name}, over {days} days" for name, days in zip(names, best["Days"])),
            f"Half of all {len(averages)} traps catch less than this",
        ],
        hovertemplate="<b>%{x:.1f} insects per day</b><br>%{customdata}<extra></extra>",
    )  # fmt: skip
    figure.update_layout(hovermode="closest")
    figure.update_xaxes(showgrid=True, gridcolor=GRID, showline=False, ticks="", rangemode="tozero")
    figure.update_yaxes(
        autorange="reversed", showgrid=False, showline=True, linecolor=AXIS, dtick=1
    )

    return Answer(
        f"Trap {best.index[0]} leads with {leader:.1f} insects per day. "
        + ("The typical trap catches far fewer: the" if median < leader / 2 else "The")
        + f" median over {len(averages)} traps is {median:.1f}.",
        ["Traps with fewer than 7 days of readings are left out."],
        tables={"All traps": averages.rename_axis("Trap").reset_index()},
        figures={
            f"The {len(best)} traps with the highest average, and the median of all traps": (figure)
        },
    )
