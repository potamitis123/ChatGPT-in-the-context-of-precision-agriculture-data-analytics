import pandas as pd

from ..answer import Answer, CannotAnswer
from ..data import day_and_month, evening_of
from ..interactive import bar_chart, step_by_step
from .cq12 import hour_axis, night_readings


def catch_by_night(data: pd.DataFrame) -> pd.DataFrame:
    """Insects per night and hour. Hours after midnight belong to the evening before."""
    night = night_readings(data)
    night["Night"] = evening_of(night["Timestamp"])
    return night.groupby(["Night", "Position", "Hour"])["Counts"].sum().reset_index()


def answer(data: pd.DataFrame) -> Answer:
    totals = catch_by_night(data)
    if not totals["Counts"].any():
        raise CannotAnswer("No trap in this dataset caught an insect between 18:00 and 06:59.")
    nights = pd.date_range(totals["Night"].min(), totals["Night"].max())
    bars = totals[totals["Counts"] > 0].reset_index(drop=True)
    number = (bars["Night"] - nights[0]).dt.days

    ticks = [day for day, night in enumerate(nights) if night.day in (1, 15)]
    chart = bar_chart(
        number, bars["Position"], bars["Counts"],
        pd.DataFrame(
            {
                "night": bars["Night"].astype("datetime64[ms]").astype("int64"),
                "hour": bars["Hour"],
                "insects": bars["Counts"],
            }
        ),
        "<b>%{customdata[2]:,} insects</b><br>Night of %{customdata[0]|%-d %B}, "
        "%{customdata[1]:02d}:00",
        camera=(45, 30),
        scene={
            "xaxis": {
                "title": {"text": "Date"},
                "range": [-1, len(nights)],
                "tickvals": ticks,
                "ticktext": [f"{nights[day].day} {nights[day]:%b}" for day in ticks],
            },
            "yaxis": hour_axis(2) | {"range": [-1, 13]},
            "aspectratio": {"x": 1.9, "y": 0.8, "z": 0.7},
            "distance": 2.25,
        },
    )  # fmt: skip
    shown = [(number <= day).sum() for day in range(len(nights))]
    step_by_step(chart, shown, [f"Night of {day_and_month(night)} {night:%Y}" for night in nights])

    per_night = totals.groupby("Night")["Counts"].sum()
    running = per_night.cumsum() / per_night.sum()
    traps = data.groupby(data["Timestamp"].dt.normalize())["Name"].nunique()
    fewest, most = traps.idxmin(), traps.idxmax()
    return Answer(
        f"The night of {day_and_month(per_night.idxmax())} brought the most insects, "
        f"{per_night.max():,}. Half of the season's night-time catch was in by the night of "
        f"{day_and_month((running >= 0.5).idxmax())}.",
        [
            "Hours after midnight count with the evening before, so that each night stays whole.",
            f"The bars add up all traps, and the number of traps changed: from {traps.min()} on "
            f"{day_and_month(fewest)} to {traps.max()} on {day_and_month(most)}. Q5 shows the "
            "catch per trap.",
        ],
        tables={
            "Catch per night": per_night.rename("Insects")
            .rename_axis("Night of")
            .reset_index()
            .assign(**{"Night of": lambda table: table["Night of"].dt.strftime("%Y-%m-%d")})
        },
        figures={"The season builds up night by night; move the slider to any night": chart},
    )
