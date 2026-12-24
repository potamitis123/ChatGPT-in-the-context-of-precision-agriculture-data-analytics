import pandas as pd

from ..answer import Answer
from ..charts import axis, chart, dates, from_zero, panels
from ..data import daily_counts, day_and_month, sample_traps
from ..plotting import BLUE


def by_month(daily: pd.DataFrame, min_days: int = 7) -> pd.DataFrame:
    """Average catch per trap and day in each month, over all traps and over the steady ones.

    The steady traps ran on at least `min_days` days of every month, so their months can be
    compared even though the set of running traps changes.
    """
    month = daily["Date"].dt.to_period("M")
    days = daily.groupby(["Name", month]).size().unstack(fill_value=0)
    steady = daily["Name"].isin(days.index[(days >= min_days).all(axis=1)])
    return pd.DataFrame(
        {
            "All traps": daily.groupby(month)["Counts"].mean(),
            "Traps running": daily.groupby(month).size() / daily.groupby(month)["Date"].nunique(),
            "Steady traps": daily[steady].groupby(month)["Counts"].mean(),
        }
    ).assign(**{"Number of steady traps": daily.loc[steady, "Name"].nunique()})


def in_words(monthly: pd.Series) -> str:
    return ", ".join(f"{count:.1f} in {month:%B}" for month, count in monthly.items())


def answer(data: pd.DataFrame, n_traps: int = 5, seed: int | None = None) -> Answer:
    daily = daily_counts(data)
    network = daily.groupby("Date")["Counts"].mean().asfreq("D")
    weekly = network.rolling(7, center=True).mean()
    monthly = by_month(daily)

    overall = dates(chart("Insects per running trap and day", 300, legend=True))
    for name, values, line in [
        ("Daily", network, {"color": "#84b9f3", "width": 1.5}),
        ("7-day average", weekly, {"color": BLUE, "width": 2.5}),
    ]:
        overall.add_scatter(
            x=values.index, y=values, mode="lines", line=line, name=name,
            hovertemplate="<b>%{y:.1f}</b>",
        )  # fmt: skip
    overall.update_yaxes(rangemode="tozero")

    traps = sample_traps(data, n_traps, seed)
    single = dates(panels([(f"Trap {trap}", "Insects per day") for trap in traps], 100))
    for panel, trap in enumerate(traps):
        rows = daily[daily["Name"] == trap].set_index("Date")["Counts"].asfreq("D")
        # Missing days break the line; the dots show days that stand alone.
        single.add_scatter(
            x=rows.index, y=rows, yaxis=axis(panel), mode="lines+markers", name=f"Trap {trap}",
            line={"color": BLUE, "width": 1.8}, marker={"size": 4},
            hovertemplate="<b>%{y:,}</b>",
        )  # fmt: skip
        from_zero(single, max(rows.max(), 1), panel)
    single.update_yaxes(nticks=4)

    notes = []
    steady = monthly["Number of steady traps"].iloc[0]
    if len(monthly) > 1 and steady:
        running = ", ".join(
            f"{n:.0f} in {month:%B}" for month, n in monthly["Traps running"].items()
        )
        notes.append(
            f"The number of traps running on a day changed: {running}. The {steady} traps that ran "
            "for at least a week of every month allow a fair comparison. They averaged "
            f"{in_words(monthly['Steady traps'])}."
        )
    return Answer(
        f"The average catch per trap and day was {in_words(monthly['All traps'])}. It peaked on "
        f"{day_and_month(network.idxmax())}, at {network.max():.1f} insects per trap.",
        notes,
        tables={
            "Average catch per trap and day": monthly.rename(index=lambda month: f"{month:%B %Y}")
            .rename_axis("Month")
            .reset_index()
        },
        figures={
            "Average catch over the season, all traps together": overall,
            f"Daily catch in {len(traps)} randomly picked traps, each on its own scale": single,
        },
    )
