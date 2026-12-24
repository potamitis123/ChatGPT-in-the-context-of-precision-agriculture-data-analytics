import numpy as np
import pandas as pd

from ..answer import Answer, CannotAnswer
from ..charts import chart
from ..data import is_night
from ..plotting import ORANGE

BINS = {
    "Temperature": ("°C", [-np.inf, 10, 20, 30, 40, np.inf]),
    # Humidity cannot leave 0 to 100%.
    "Humidity": ("%", [0, 10, 20, 30, 40, 50, 60, 70, 80, 90, 100]),
}


def average_by_bin(data: pd.DataFrame, column: str) -> pd.DataFrame:
    """Average hourly catch of a trap in each bin, from the first to the last bin with readings."""
    unit, edges = BINS[column]
    labels = [
        f"≤{b}" if a == -np.inf else f">{a}" if b == np.inf else f"{a}–{b}"
        for a, b in zip(edges, edges[1:])
    ]
    bins = pd.cut(data[column], bins=edges, labels=labels, include_lowest=True)
    counts = data["Counts"].groupby(bins, observed=False)
    table = pd.DataFrame({"Readings": counts.size(), "Insects per trap and hour": counts.mean()})
    used = np.flatnonzero(table["Readings"])
    table = table.iloc[used[0] : used[-1] + 1] if len(used) else table.iloc[:0]
    return table.rename_axis(f"{column} ({unit})")


def same_hours(hot: pd.DataFrame, mild: pd.DataFrame) -> tuple[float, float]:
    """Average catch in `hot`, and what `mild` gives for the same mix of hours."""
    mild_by_hour = mild.groupby(mild["Timestamp"].dt.hour)["Counts"].mean()
    return hot["Counts"].mean(), hot["Timestamp"].dt.hour.map(mild_by_hour).mean()


def answer(data: pd.DataFrame, min_readings: int = 100) -> Answer:
    night = data[is_night(data)]
    if not night["Counts"].any():
        raise CannotAnswer("No trap in this dataset caught an insect between 21:00 and 04:59.")
    tables = {column: average_by_bin(night, column) for column in BINS}

    # The same scale in both charts, so that their bars can be compared.
    highest = pd.concat(tables.values())["Insects per trap and hour"].max()
    figures = {}
    for column, table in tables.items():
        figure = chart("Insects per trap and hour", 240, zoom=False)
        figure.add_bar(
            x=table.index.astype(str), y=table["Insects per trap and hour"],
            marker={"color": ORANGE, "cornerradius": 4}, customdata=table["Readings"],
            hovertemplate="<b>%{y:.2f} insects</b> from %{customdata:,} readings<extra></extra>",
        )  # fmt: skip
        figure.update_layout(bargap=0.7 if len(table) < 8 else 0.5)
        figure.update_xaxes(title_text=table.index.name, type="category", showspikes=False)
        figure.update_yaxes(range=[0, highest * 1.05])
        figures[f"Average hourly catch at night, 21:00 to 04:59, by {column.lower()}"] = figure

    elsewhere = 1 - night["Counts"].sum() / data["Counts"].sum()
    notes = [
        "Only the hours from 21:00 to 04:59 count, when these moths fly. Counts at other hours "
        f"are treated as false alarms; they are {elsewhere:.0%} of the total."
    ]
    impossible = int((~night["Humidity"].between(0, 100) & night["Humidity"].notna()).sum())
    if impossible:
        notes.append(
            f"{impossible:,} night readings have a humidity below 0 or above 100%. That is a "
            "sensor error, so the humidity chart leaves them out."
        )
    hot, mild = night[night["Temperature"] > 30], night[night["Temperature"].between(10, 30)]
    if len(hot) < min_readings:
        text = "There are too few night readings above 30 °C to say what heat does. "
    else:
        in_heat, expected = same_hours(hot, mild)
        text = (
            f"The catch falls above 30 °C: {in_heat:.2f} insects per trap and hour, against "
            f"{expected:.2f} between 10 and 30 °C at the same hours of the night. "
            if in_heat < expected / 2
            else "There is no sharp temperature threshold. "
        )
        early = hot["Timestamp"].dt.hour.isin([21, 22]).mean()
        notes.append(
            f"{early:.0%} of the night readings above 30 °C are from 21:00 to 22:59, before the "
            "busiest hours. That is why the comparison uses the same hours of the night."
        )
    humid = tables["Humidity"]
    humid = humid.loc[humid["Readings"] >= min_readings, "Insects per trap and hour"]
    if len(humid):
        text += (
            f"For humidity, the catch is highest at {humid.idxmax()}% ({humid.max():.2f}) "
            f"and lowest at {humid.idxmin()}% ({humid.min():.2f})."
        )
    return Answer(
        text.strip(),
        notes,
        tables={f"By {column.lower()}": table.reset_index() for column, table in tables.items()},
        figures=figures,
    )
