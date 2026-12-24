import pandas as pd

from ..answer import Answer, CannotAnswer
from ..charts import chart, color_bar, day_list, heat_axes
from ..data import day_and_month, is_night
from ..interactive import plotly_scale
from ..plotting import BLUES

FIRST_HOUR = 21


def activity_by_hour_and_day(data: pd.DataFrame) -> pd.DataFrame:
    """Total catch of all traps, with hours as rows and days as columns.

    A column holds the 24 hours from 21:00 on its date, so that no night is cut at midnight.
    Hours without any reading are missing.
    """
    start = (data["Timestamp"] - pd.Timedelta(hours=FIRST_HOUR)).dt.normalize()
    activity = data.pivot_table(
        values="Counts",
        index=data["Timestamp"].dt.hour.rename("Hour"),
        columns=start.rename("Date"),
        aggfunc="sum",
    )
    return activity.reindex([(FIRST_HOUR + row) % 24 for row in range(24)])


def answer(data: pd.DataFrame) -> Answer:
    if not data["Counts"].any():
        raise CannotAnswer("No trap in this dataset caught an insect.")
    activity = activity_by_hour_and_day(data)
    by_hour = activity.sum(axis=1)
    night_share = data.loc[is_night(data), "Counts"].sum() / data["Counts"].sum()

    figure = chart("Hour of the day", 400)
    hours = [
        [day_and_month(day + pd.Timedelta(days=int(hour < FIRST_HOUR))) + f", from {hour:02}:00"
         for day in activity.columns]
        for hour in activity.index
    ]  # fmt: skip
    figure.add_heatmap(
        x=day_list(activity.columns), y=list(range(24)), z=activity, zmin=0, text=hours,
        colorscale=plotly_scale(BLUES), colorbar=color_bar("Insects"),
        hovertemplate="<b>%{z:,} insects</b><br>%{text}<extra></extra>", hoverongaps=False,
    )  # fmt: skip
    heat_axes(figure, first=FIRST_HOUR)

    return Answer(
        f"{'They are nocturnal. ' if night_share > 0.5 else ''}{night_share:.0%} of all insects "
        "were caught from 21:00 to 04:59, "
        f"and the busiest hour of the day starts at {by_hour.idxmax():02}:00.",
        tables={
            "Total catch by hour": pd.DataFrame(
                {
                    "Hour": [f"{hour:02}:00" for hour in by_hour.index],
                    "Insects": by_hour.astype(int).to_numpy(),
                    "Share (%)": (100 * by_hour / by_hour.sum()).to_numpy(),
                }
            )
        },
        figures={"Insects caught by all traps, from 21:00 on each date; darker means more": figure},
    )
