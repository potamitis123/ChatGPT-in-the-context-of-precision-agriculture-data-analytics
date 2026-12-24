import numpy as np
import pandas as pd

from ..answer import Answer, CannotAnswer
from ..charts import chart
from ..interactive import bar_chart, from_above, rotating, weighted_quantiles


def to_bins(values: pd.Series) -> pd.Series:
    """The nearest whole number, with halves going up."""
    return np.floor(values + 0.5).astype(int)


def catch_by_climate(data: pd.DataFrame) -> pd.DataFrame:
    """Insects per whole °C and whole % of humidity, for the combinations with a catch."""
    data = data.dropna(subset=["Temperature", "Humidity"])
    bins = [to_bins(data["Temperature"]), to_bins(data["Humidity"])]
    totals = data.groupby(bins)["Counts"].sum()
    return totals[totals > 0].reset_index()


def answer(data: pd.DataFrame) -> Answer:
    totals = catch_by_climate(data)
    if totals.empty:
        raise CannotAnswer("No trap in this dataset caught an insect.")
    temperature, humidity, counts = (totals[c] for c in ("Temperature", "Humidity", "Counts"))

    bars = bar_chart(
        temperature, humidity, counts, totals,
        "<b>%{customdata[2]:,} insects</b><br>%{customdata[0]} °C, %{customdata[1]}% humidity",
        camera=(-45, 30),
        scene={
            "xaxis": {"title": {"text": "Temperature (°C)"}},
            "yaxis": {"title": {"text": "Humidity (%)"}},
            "aspectratio": {"x": 1.1, "y": 1.3, "z": 0.7},
        },
    )  # fmt: skip

    flat = from_above(
        chart("Humidity (%)", 380), temperature, humidity, counts,
        "<b>%{customdata:,} insects</b><br>%{x} °C, %{y}% humidity<extra></extra>",
    )  # fmt: skip
    flat.update_xaxes(title_text="Temperature (°C)")

    peak = totals.loc[counts.idxmax()]
    low_t, high_t = weighted_quantiles(temperature, counts, (0.25, 0.75))
    low_h, high_h = weighted_quantiles(humidity, counts, (0.25, 0.75))
    return Answer(
        f"The middle half of the insects was caught between {low_t} "
        f"and {high_t} °C, and the middle half between {low_h} and {high_h}% humidity. The "
        f"highest bar is {peak['Temperature']} °C with {peak['Humidity']}%: "
        f"{peak['Counts']:,} insects.",
        [
            "The bars are totals, so weather that occurs often also collects more insects. CQ8 "
            "compares averages per hour instead."
        ],
        tables={
            "Highest bars": totals.nlargest(20, "Counts").set_axis(
                ["Temperature (°C)", "Humidity (%)", "Insects"], axis=1
            )
        },
        figures={
            "Insects caught at each temperature and humidity": rotating(bars),
            "The same totals seen from above": flat,
        },
    )
