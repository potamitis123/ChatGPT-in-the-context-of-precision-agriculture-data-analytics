import pandas as pd

from ..answer import Answer
from ..charts import axis, from_zero, panels
from ..plotting import AQUA, BLUE, ORANGE


def answer(data: pd.DataFrame, peak_hours: int = 5) -> Answer:
    hourly = data.groupby(data["Timestamp"].dt.hour.rename("Hour"))[
        ["Counts", "Temperature", "Humidity"]
    ].mean()
    peak = hourly.nlargest(peak_hours, "Counts")
    rest = hourly.drop(peak.index)

    # From noon to noon, so that midnight does not cut the night in two.
    ordered = hourly.loc[[*range(12, 24), *range(12)]] if len(hourly) == 24 else hourly
    names = [f"{hour:02}:00" for hour in ordered.index]
    figure = panels(
        [
            ("Insects per trap", "average per hour"),
            ("Temperature", "°C"),
            ("Humidity", "%"),
        ],
        150,
        zoom=False,
    )
    for panel, (column, color, form, unit) in enumerate(
        [
            ("Counts", BLUE, ".2f", ""),
            ("Temperature", ORANGE, ".1f", " °C"),
            ("Humidity", AQUA, ".0f", "%"),
        ]
    ):
        figure.add_scatter(
            x=names, y=ordered[column], yaxis=axis(panel), mode="lines+markers",
            line={"color": color, "width": 2}, marker={"size": 6},
            name="Insects per trap" if column == "Counts" else column,
            hovertemplate=f"<b>%{{y:{form}}}{unit}</b>",
        )  # fmt: skip
    for position, hour in enumerate(ordered.index):
        if hour in peak.index:
            figure.add_shape(
                type="rect", x0=position - 0.5, x1=position + 0.5, yref="paper", y0=0, y1=1,
                fillcolor=BLUE, opacity=0.08, line_width=0, layer="below",
            )  # fmt: skip
    figure.update_xaxes(tickvals=names[::3])
    from_zero(figure, hourly["Counts"].max())

    cooler = peak["Temperature"].mean() < rest["Temperature"].mean()
    damper = peak["Humidity"].mean() > rest["Humidity"].mean()
    hours = ", ".join(f"{hour:02}:00" for hour in peak.index)
    return Answer(
        f"The {peak_hours} busiest hours, busiest first, start at {hours}. They average "
        f"{peak['Temperature'].mean():.1f} °C and {peak['Humidity'].mean():.0f}% humidity, "
        f"against {rest['Temperature'].mean():.1f} °C and {rest['Humidity'].mean():.0f}% in the "
        "other hours.",
        [
            "Insects are most active in the cooler, damper part of the day. That is when night "
            "falls, so this alone does not show that temperature or humidity drives the activity."
        ]
        if cooler and damper
        else [],
        tables={
            "Average by hour": hourly.rename(
                index=lambda hour: f"{hour:02}:00",
                columns={
                    "Counts": "Insects per trap",
                    "Temperature": "Temperature (°C)",
                    "Humidity": "Humidity (%)",
                },
            ).reset_index()
        },
        figures={
            f"Averages over all traps and days, from noon to noon; the {peak_hours} busiest hours "
            "are shaded": figure
        },
    )
