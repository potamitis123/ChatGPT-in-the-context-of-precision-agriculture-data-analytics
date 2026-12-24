import pandas as pd

from ..answer import Answer
from ..data import daily_counts, weekly_groups
from ..places import NOTE, place_labels


def answer(data: pd.DataFrame) -> Answer:
    weekly = data.groupby(weekly_groups(data))["Counts"].sum().reset_index()
    periods = {
        "hour": (data, lambda row: f"{row['Timestamp']:%Y-%m-%d %H:%M}"),
        "day": (daily_counts(data), lambda row: f"{row['Date']:%Y-%m-%d}"),
        "week": (weekly, lambda row: f"{row['Year']}, week {row['Week']}"),
    }
    location = data.groupby("Name")[["Lat", "Long"]].last()

    rows, ties = [], []
    for period, (counts, when) in periods.items():
        for extreme, index in [
            ("Highest", counts["Counts"].idxmax()),
            ("Lowest", counts["Counts"].idxmin()),
        ]:
            row = counts.loc[index]
            lat, long = location.loc[row["Name"]]
            rows.append(
                {
                    "Extreme": f"{extreme} {period}",
                    "Trap": row["Name"],
                    "Insects": int(row["Counts"]),
                    "When": when(row),
                    "Lat": lat,
                    "Long": long,
                }
            )
        tied = int((counts["Counts"] == counts["Counts"].min()).sum())
        ties.append(f"{tied:,} of {len(counts):,} trap-{period}s")
    extremes = pd.DataFrame(rows)
    extremes.insert(4, "Nearest place", place_labels(extremes))

    top = extremes.set_index("Extreme")
    text = "The highest catches were " + ", ".join(
        f"{top.loc[f'Highest {period}', 'Insects']:,} insects in one {period} "
        f"(trap {top.loc[f'Highest {period}', 'Trap']})"
        for period in periods
    )
    lowest = top.loc["Lowest hour", "Insects"]
    traps = data.loc[data["Counts"] == lowest, "Name"].nunique()
    unique = "only in one trap" if traps == 1 else "and it was not unique to one trap"
    text += f". The lowest hourly count was {lowest}, {unique}."

    peaks = _peaks_with_neighbours(data)
    notes = [
        f"The lowest value is shared by {', '.join(ties)}. "
        "The table names only the first trap that has it."
    ]
    if not peaks.iloc[0][["Hour before", "Hour after"]].fillna(0).any():
        notes.append(
            f"The highest hourly reading stands alone: trap {peaks.iloc[0]['Trap']} recorded no "
            "insects in the hours around it, so it may be a sensor fault rather than a catch."
        )
    notes.append(NOTE)
    return Answer(
        text,
        notes,
        tables={"Extremes": extremes, "Five highest hourly readings": peaks},
    )


def _peaks_with_neighbours(data: pd.DataFrame, size: int = 5) -> pd.DataFrame:
    """The largest hourly readings beside what the same trap recorded an hour either side."""
    counts = data.set_index(["Name", "Timestamp"])["Counts"]
    hour = pd.Timedelta(hours=1)
    return pd.DataFrame(
        {
            "Trap": row["Name"],
            "When": f"{row['Timestamp']:%Y-%m-%d %H:%M}",
            "Hour before": counts.get((row["Name"], row["Timestamp"] - hour)),
            "Insects": int(row["Counts"]),
            "Hour after": counts.get((row["Name"], row["Timestamp"] + hour)),
        }
        for _, row in data.nlargest(size, "Counts").iterrows()
    )
