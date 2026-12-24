import pandas as pd

from ..answer import Answer
from ..charts import chart, dates, dot, from_zero
from ..data import busiest_trap, day_and_month, has_trap, is_night, select_trap
from ..plotting import ORANGE


def high_outliers(readings: pd.DataFrame) -> pd.DataFrame:
    """Readings above Q3 + 1.5 IQR, judged separately for each hour of the day."""
    by_hour = readings.groupby(readings["Timestamp"].dt.hour)["Counts"]
    q1, q3 = by_hour.transform("quantile", 0.25), by_hour.transform("quantile", 0.75)
    limit = q3 + 1.5 * (q3 - q1)
    return readings.assign(Limit=limit)[readings["Counts"] > limit]


NAMED = 213  # The trap in the question.


def answer(data: pd.DataFrame, trap=None) -> Answer:
    notes = ["An outlier is a count above Q3 + 1.5 × IQR for that hour of the day."]
    if trap is None:
        trap = NAMED if has_trap(data, NAMED) else busiest_trap(data)
        if trap != NAMED:
            notes.insert(
                0,
                f"The question names trap {NAMED}, which is not in this dataset. This uses trap "
                f"{trap}, which caught the most insects at night.",
            )
    readings = select_trap(data, trap)
    readings = readings[is_night(readings)]
    outliers = high_outliers(readings)

    figure = dates(chart("Insects per hour", 340, legend=True))
    # Hours without a reading, such as the whole daytime, break the line.
    series = readings.set_index("Timestamp")["Counts"].asfreq("h")
    figure.add_scatter(
        x=series.index, y=series, mode="lines+markers", name="Night-time reading",
        line={"color": "#9aa5b1", "width": 1.2}, marker={"size": 3},
        hovertemplate="<b>%{y} insects</b><br>%{x|%-d %B, %H:%M}<extra></extra>",
    )  # fmt: skip
    figure.add_scatter(
        x=outliers["Timestamp"], y=outliers["Counts"], mode="markers", name="High outlier",
        marker=dot(ORANGE), customdata=outliers["Limit"],
        hovertemplate="<b>%{y} insects, a high outlier</b><br>%{x|%-d %B, %H:%M}"
        "<br>Limit for this hour: %{customdata:.1f}<extra></extra>",
    )  # fmt: skip
    figure.update_layout(hovermode="closest", hoverdistance=30)
    from_zero(figure, readings["Counts"].max())

    text = (
        f"Trap {trap} has {len(outliers)} high outlier{'s' if len(outliers) != 1 else ''} among "
        f"{len(readings):,} night-time readings"
    )
    if len(outliers):
        peak = outliers.loc[outliers["Counts"].idxmax()]
        text += (
            f". The largest is {peak['Counts']:.0f} insects, on "
            f"{day_and_month(peak['Timestamp'])} at {peak['Timestamp']:%H:%M}"
        )
    return Answer(
        text + ".",
        notes,
        tables={
            "Outlier events": pd.DataFrame(
                {
                    "When": outliers["Timestamp"].dt.strftime("%Y-%m-%d %H:%M"),
                    "Insects": outliers["Counts"].astype(int),
                    "Limit for that hour": outliers["Limit"],
                }
            )
        },
        figures={f"Trap {trap}, 21:00 to 04:59, with its high outliers": figure},
    )
