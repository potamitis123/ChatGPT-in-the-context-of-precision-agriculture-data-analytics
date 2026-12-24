import pandas as pd

from ..answer import Answer
from ..charts import axis, color_bar, day_list, heat_axes, panels
from ..data import day_and_month, filled_in_hours
from ..interactive import plotly_scale
from ..plotting import BLUES, ORANGES


def answer(data: pd.DataFrame) -> Answer:
    hour = data["Timestamp"].dt.hour.rename("Hour")
    day = data["Timestamp"].dt.normalize().rename("Date")
    humidity, temperature = (
        data.pivot_table(values=column, index=hour, columns=day)
        for column in ("Humidity", "Temperature")
    )

    figure = panels([("Humidity", "Hour of the day"), ("Temperature", "Hour of the day")], 280)
    for panel, (table, colors, highest, unit) in enumerate(
        [(humidity, BLUES, 100, "%"), (temperature, ORANGES, 60, " °C")]
    ):
        low, high = figure.layout[axis(panel).replace("y", "yaxis")].domain
        figure.add_heatmap(
            x=day_list(table.columns), y=table.index, z=table.astype("float32"), zmin=0,
            zmax=highest, yaxis=axis(panel), colorscale=plotly_scale(colors),
            colorbar=color_bar(unit.strip(), y=low, yanchor="bottom", len=high - low),
            hovertemplate=f"<b>%{{z:.1f}}{unit}</b><br>%{{x|%-d %B}}, from %{{y:02d}}:00"
            "<extra></extra>",
        )  # fmt: skip
    heat_axes(figure, 2)

    # A day on which most traps repeat their last values looks like odd weather, but is not.
    filled = filled_in_hours(data).groupby(day).mean()
    notes = [
        f"The stripe on {day_and_month(date)} is not weather: {share:.0%} of that day's values "
        "were filled in with the last known ones."
        for date, share in filled[filled > 0.5].items()
    ]

    climate = data.groupby(hour)[["Temperature", "Humidity"]].mean()
    opposite = climate["Temperature"].corr(climate["Humidity"]) < -0.7
    warmest, coolest = climate["Temperature"].idxmax(), climate["Temperature"].idxmin()
    return Answer(
        f"{'The two mirror each other through the day. ' if opposite else ''}"
        f"{warmest:02}:00 is the warmest hour "
        f"({climate.loc[warmest, 'Temperature']:.1f} °C, {climate.loc[warmest, 'Humidity']:.0f}% "
        f"humidity) and {coolest:02}:00 the coolest "
        f"({climate.loc[coolest, 'Temperature']:.1f} °C, {climate.loc[coolest, 'Humidity']:.0f}%).",
        notes,
        tables={
            "Average by hour": pd.DataFrame(
                {
                    "Hour": [f"{hour:02}:00" for hour in climate.index],
                    "Temperature (°C)": climate["Temperature"].to_numpy(),
                    "Humidity (%)": climate["Humidity"].to_numpy(),
                }
            )
        },
        figures={"Average over all traps, by hour and day": figure},
    )
