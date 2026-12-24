import pandas as pd

from ..answer import Answer, CannotAnswer
from ..charts import chart, dot
from ..data import sample_traps, with_reliable_climate
from ..plotting import BLUE, ORANGE


def box_numbers(readings: pd.Series) -> dict:
    """What a box plot draws; the whiskers end at the last reading within 1.5 box heights."""
    lower, median, upper = readings.quantile([0.25, 0.5, 0.75])
    reach = 1.5 * (upper - lower)
    inside = readings[readings.between(lower - reach, upper + reach)]
    return {
        "q1": lower, "median": median, "q3": upper,
        "lowerfence": inside.min(), "upperfence": inside.max(),
    }  # fmt: skip


def answer(data: pd.DataFrame, n_traps: int = 5, seed: int | None = 0) -> Answer:
    per_trap = data.groupby("Name")["Temperature"].agg(["min", "median", "mean", "max"])
    reliable, note = with_reliable_climate(data)
    averages = reliable.groupby("Name")["Temperature"].mean()
    if averages.empty:
        raise CannotAnswer("No trap has a week of varying temperatures.")

    traps = sorted(sample_traps(data, n_traps, seed))
    boxes = pd.DataFrame(
        [box_numbers(data.loc[data["Name"] == trap, "Temperature"]) for trap in traps]
    )
    names = [f"Trap {trap}" for trap in traps]
    lowest, highest = per_trap.loc[traps, "min"], per_trap.loc[traps, "max"]

    figure = chart("Temperature (°C)", 380, legend=True, zoom=False)
    figure.add_box(
        x=names, **{column: boxes[column] for column in boxes}, width=0.42, boxpoints=False,
        line={"color": "#1b64be", "width": 1.5}, fillcolor="#cce3fd", hoverinfo="skip",
        name="Middle half", showlegend=False,
    )  # fmt: skip
    figure.add_scatter(
        x=names, y=highest, mode="markers", marker=dot(ORANGE, 11), name="Maximum",
        hoverinfo="skip",
    )  # fmt: skip
    figure.add_scatter(
        x=names, y=lowest, mode="markers", marker=dot(BLUE, 11), name="Minimum", hoverinfo="skip"
    )
    # One label per trap with all its numbers, wherever the pointer is above its name.
    figure.add_scatter(
        x=names, y=boxes["median"], mode="markers", marker={"opacity": 0}, showlegend=False,
        customdata=boxes[["q1", "q3"]].assign(low=lowest.to_numpy(), high=highest.to_numpy()),
        hovertemplate="<b>%{x}</b><br>Maximum %{customdata[3]:.1f} °C"
        "<br>Middle half %{customdata[0]:.1f} to %{customdata[1]:.1f} °C"
        "<br>Median %{y:.1f} °C<br>Minimum %{customdata[2]:.1f} °C<extra></extra>",
    )  # fmt: skip
    figure.update_layout(hovermode="x")
    figure.update_xaxes(showspikes=False)

    return Answer(
        f"Average temperature runs from {averages.min():.1f} °C (trap {averages.idxmin()}) to "
        f"{averages.max():.1f} °C (trap {averages.idxmax()}) across {len(averages)} traps. "
        f"Single readings span {per_trap['min'].min():.1f} to {per_trap['max'].max():.1f} °C.",
        [note] if note else [],
        tables={
            "Traps in the plot (°C)": per_trap.loc[traps]
            .rename(columns=str.capitalize)
            .rename_axis("Trap")
            .reset_index()
        },
        figures={
            f"Temperature in {len(traps)} randomly picked traps; a box holds the middle half of "
            "the hourly readings": figure
        },
    )
