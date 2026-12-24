import pandas as pd

from ..answer import Answer, CannotAnswer
from ..charts import chart
from ..interactive import bar_chart, from_above, rotating, weighted_quantiles
from .cq11 import to_bins

NIGHT = [18, 19, 20, 21, 22, 23, 0, 1, 2, 3, 4, 5, 6]


def night_readings(data: pd.DataFrame) -> pd.DataFrame:
    """Readings from 18:00 to 06:59, with their place in the night (0 for 18:00)."""
    hour = data["Timestamp"].dt.hour
    night = data[hour.isin(NIGHT)]
    return night.assign(Hour=hour, Position=(hour - NIGHT[0]) % 24)


def catch_by_hour(data: pd.DataFrame, coolest: int = 5, warmest: int = 40) -> pd.DataFrame:
    """Insects per hour of the night and whole °C, for the combinations with a catch."""
    night = night_readings(data.dropna(subset="Temperature"))
    night["Temperature"] = to_bins(night["Temperature"])
    night = night[night["Temperature"].between(coolest, warmest)]
    totals = night.groupby(["Position", "Hour", "Temperature"])["Counts"].sum()
    return totals[totals > 0].reset_index()


def hour_axis(step: int = 1) -> dict:
    return {
        "title": {"text": "Hour"},
        "tickvals": list(range(0, len(NIGHT), step)),
        "ticktext": [f"{hour:02}" for hour in NIGHT[::step]],
    }


def answer(data: pd.DataFrame) -> Answer:
    totals = catch_by_hour(data)
    if totals.empty:
        raise CannotAnswer("No trap in this dataset caught an insect between 18:00 and 06:59.")
    bars = bar_chart(
        totals["Temperature"], totals["Position"], totals["Counts"],
        totals[["Hour", "Temperature", "Counts"]],
        "<b>%{customdata[2]:,} insects</b><br>%{customdata[1]} °C, from %{customdata[0]:02d}:00",
        camera=(-45, 30),
        scene={
            "xaxis": {"title": {"text": "Temperature (°C)"}},
            "yaxis": hour_axis(2),
            "aspectratio": {"x": 1.4, "y": 0.9, "z": 0.7},
        },
    )  # fmt: skip

    flat = from_above(
        chart("Hour of the night", 340), totals["Temperature"], totals["Position"],
        totals["Counts"], "<b>%{customdata:,} insects</b><br>%{x} °C, from %{text}<extra></extra>",
        rows=[f"{hour:02}:00" for hour in NIGHT],
    )  # fmt: skip
    flat.update_xaxes(title_text="Temperature (°C)")
    flat.update_yaxes(
        autorange="reversed", tickvals=list(range(0, len(NIGHT), 2)),
        ticktext=[f"{hour:02}:00" for hour in NIGHT[::2]],
    )  # fmt: skip

    per_hour = totals.groupby("Position")["Counts"].sum()
    typical = {
        position: weighted_quantiles(rows["Temperature"], rows["Counts"], [0.5])[0]
        for position, rows in totals.groupby("Position")
    }
    busiest = per_hour.idxmax()
    table = pd.DataFrame(
        {
            "Hour": [f"{NIGHT[position]:02}:00" for position in per_hour.index],
            "Insects": per_hour.to_numpy(),
            "Typical temperature of a catch (°C)": [typical[p] for p in per_hour.index],
        }
    )
    text = (
        f"The hour from {NIGHT[busiest]:02}:00 brings the most insects, "
        f"{per_hour[busiest]:,} over the season, typically at {typical[busiest]} °C."
    )
    evening, dawn = NIGHT.index(21), NIGHT.index(4)
    if typical.get(evening, 0) > typical.get(dawn, 99):
        text += (
            f" The catch moves to cooler air as the night goes on: half of the insects caught "
            f"from 21:00 came at {typical[evening]} °C or less, and half of those from 04:00 at "
            f"{typical[dawn]} °C or less."
        )
    return Answer(
        text,
        ["Only readings from 18:00 to 06:59 and from 5 to 40 °C are included."],
        tables={"Catch by hour of the night": table},
        figures={
            "Insects caught at each hour and temperature of the night": rotating(bars),
            "The same totals seen from above": flat,
        },
    )
