import numpy as np
import pandas as pd
from scipy import stats

from ..answer import Answer, CannotAnswer
from ..charts import axis, chart, dates, panels
from ..data import (
    busiest_trap,
    day_and_month,
    distances_km,
    has_trap,
    select_trap,
    trap_locations,
)
from ..plotting import BLUE, ORANGE


def spectrum(counts: pd.Series) -> pd.Series:
    """FFT magnitude of an hourly series for the positive frequencies, in cycles per hour.

    Missing hours take the average, so that later hours keep their place in time.
    """
    counts = counts.asfreq("h").fillna(counts.mean())
    return pd.Series(np.abs(np.fft.rfft(counts)), index=np.fft.rfftfreq(len(counts)))


NAMED = 213, 217  # The traps in the question.


def nearest_running_with(data: pd.DataFrame, trap) -> tuple:
    """The closest trap that caught something and shares half of this trap's hours, and its km."""
    own = select_trap(data, trap)
    others = data[data["Name"].astype(str) != str(trap)]
    traps = others[others["Timestamp"].isin(own["Timestamp"])].groupby("Name")["Counts"]
    traps = traps.agg(["size", "sum"])
    suitable = traps.index[(traps["size"] >= len(own) / 2) & (traps["sum"] > 0)]
    if suitable.empty:
        raise CannotAnswer(f"No other trap ran long enough beside trap {trap} to compare them.")
    places = trap_locations(others).drop_duplicates("Name").set_index("Name").loc[suitable]
    distance = pd.Series(distances_km(own.head(1), places)[0], index=suitable)
    return distance.idxmin(), distance.min()


def choose_traps(data: pd.DataFrame, trap_a, trap_b) -> tuple:
    """Fill in the traps that were not given, and say so if they are not those of the question."""
    given = trap_a is not None or trap_b is not None
    chosen = []
    if trap_a is None:
        trap_a = NAMED[0] if has_trap(data, NAMED[0]) else busiest_trap(data)
        if trap_a != NAMED[0]:
            chosen.append(f"trap {trap_a}, which caught the most insects at night")
    if trap_b is None:
        trap_b = NAMED[1]
        if not has_trap(data, trap_b) or str(trap_a) == str(trap_b):
            trap_b, km = nearest_running_with(data, trap_a)
            chosen.append(
                f"trap {trap_b}, the nearest one that ran in the same weeks ({km:.1f} km)"
            )
    if given or not chosen:
        return trap_a, trap_b, []
    missing = [f"trap {trap} is" for trap in NAMED if not has_trap(data, trap)]
    note = (
        f"The question names traps {NAMED[0]} and {NAMED[1]}, but "
        f"{'both are' if len(missing) == 2 else missing[0]} not in this dataset. This uses "
        f"{' and '.join(chosen)}."
    )
    return trap_a, trap_b, [note]


def answer(data: pd.DataFrame, trap_a=None, trap_b=None) -> Answer:
    trap_a, trap_b, notes = choose_traps(data, trap_a, trap_b)
    a, b = (select_trap(data, trap).set_index("Timestamp")["Counts"] for trap in (trap_a, trap_b))
    counts = pd.concat({trap_a: a, trap_b: b}, axis=1, join="inner").sort_index()
    if len(counts) < 3:
        raise CannotAnswer(f"Traps {trap_a} and {trap_b} share too few hours to compare.")
    for trap in counts:
        if not counts[trap].any():
            raise CannotAnswer(f"Trap {trap} caught nothing in the hours that both reported.")

    r = counts[trap_a].corr(counts[trap_b])
    t_test = stats.ttest_ind(counts[trap_a], counts[trap_b], equal_var=False)
    spectra = counts.apply(spectrum)
    period = {trap: 1 / spectra[trap].iloc[1:].idxmax() for trap in counts}

    first_catch = {
        trap: day_and_month(series[series > 0].index.min())
        for trap, series in ((trap_a, a), (trap_b, b))
    }

    colors = dict(zip(counts, (BLUE, ORANGE)))
    series = panels([(f"Trap {trap}", "Insects per hour") for trap in counts], 160, same_y=True)
    dates(series, "%-d %B, %H:%M")
    for panel, trap in enumerate(counts):
        hourly = counts[trap].asfreq("h")
        series.add_scatter(
            x=hourly.index, y=hourly, yaxis=axis(panel), mode="lines", name=f"Trap {trap}",
            line={"color": colors[trap], "width": 1.2}, hovertemplate="<b>%{y}</b>",
        )  # fmt: skip
    series.update_yaxes(rangemode="tozero")

    # Frequency 0 is only the average, so the plot starts after it.
    rhythms = spectra.iloc[1:].loc[:0.1]
    frequencies = chart("Strength of the rhythm (FFT magnitude)", 300, legend=True)
    for trap in counts:
        frequencies.add_scatter(
            x=rhythms.index, y=rhythms[trap], mode="lines", name=f"Trap {trap}",
            line={"color": colors[trap], "width": 1.8}, customdata=1 / rhythms.index,
            hovertemplate="<b>%{y:,.0f}</b>, every %{customdata:.1f} hours",
        )  # fmt: skip
    frequencies.update_yaxes(rangemode="tozero")
    frequencies.update_xaxes(
        title_text="Length of the rhythm (evenly spaced by frequency)", range=[0, 0.1],
        tickvals=[1 / 72, 1 / 24, 1 / 12], ticktext=["72 hours", "24 hours", "12 hours"],
        # Without a title the hover box would show the frequency, in cycles per hour.
        unifiedhovertitle_text="Strength of the rhythm",
    )  # fmt: skip

    level = "do not differ significantly" if t_test.pvalue >= 0.05 else "differ significantly"
    strength = "strongly" if r >= 0.7 else "moderately" if r >= 0.4 else "only weakly"
    return Answer(
        f"Hour by hour the two traps move together {strength} (r = {r:.2f}). Their average "
        f"catches, {counts[trap_a].mean():.2f} and {counts[trap_b].mean():.2f} insects per hour, "
        f"{level} (t = {t_test.statistic:.2f}, p = {t_test.pvalue:.2g}).",
        [
            *notes,
            f"They are compared over the {len(counts):,} hours that both reported, from "
            f"{day_and_month(counts.index[0])} to {day_and_month(counts.index[-1])}.",
            f"The strongest rhythm repeats every {period[trap_a]:.0f} hours in trap {trap_a} and "
            f"every {period[trap_b]:.0f} hours in trap {trap_b}.",
            f"Trap {trap_a} caught its first insect on {first_catch[trap_a]} and trap {trap_b} "
            f"on {first_catch[trap_b]}.",
        ],
        tables={
            "Comparison": pd.DataFrame(
                {
                    "Trap": list(counts),
                    "Hours": len(counts),
                    "Insects": counts.sum().astype(int).to_numpy(),
                    "Average per hour": counts.mean().to_numpy(),
                    "Highest hour": counts.max().astype(int).to_numpy(),
                }
            )
        },
        figures={
            "Hourly catch over the season": series,
            "Peaks show the rhythms that both traps follow": frequencies,
        },
    )
