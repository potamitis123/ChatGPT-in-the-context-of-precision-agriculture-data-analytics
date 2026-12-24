"""Loading the trap dataset and the selections that several questions share."""

from dataclasses import dataclass

import numpy as np
import pandas as pd

from .answer import CannotAnswer
from .places import nearest_places

COLUMNS = ["Timestamp", "Counts", "Temperature", "Humidity", "Lat", "Long", "Name"]
# Besides ISO dates such as 2025-06-01 21:00:00. In dates of numbers only, the day comes first.
DATES = ["%d-%b-%Y", "%d/%m/%Y", "%d.%m.%Y", "%d-%m-%Y"]
TIMES = [" %H:%M:%S", " %H:%M", ""]
# All traps report to one account, which logs them in its own time zone wherever they stand.
CLOCK = "Europe/Athens"


class BadFile(ValueError):
    """The file does not hold trap readings in the expected form."""


@dataclass(frozen=True)
class Region:
    """An approximate latitude/longitude box around a country."""

    name: str
    lat: tuple[float, float]
    long: tuple[float, float]

    def select(self, data: pd.DataFrame) -> pd.DataFrame:
        return data[data["Lat"].between(*self.lat) & data["Long"].between(*self.long)]


GREECE = Region("Greece", lat=(34.5, 42), long=(19, 30))
ITALY = Region("Italy", lat=(35.5, 47.5), long=(6.5, 18.5))


def load_counts(path, clock: str = CLOCK) -> pd.DataFrame:
    """Read a CSV of hourly trap readings of one season, one row per trap and hour.

    Rows without a count are left out. Temperature and humidity may be empty. The times in the file
    are those of the time zone `clock`; see `to_local_time` for what becomes of them.
    """
    data = pd.read_csv(path, low_memory=False)
    missing = [column for column in COLUMNS if column not in data.columns]
    if missing:
        raise BadFile(f"{path} is missing the column(s): {', '.join(missing)}")
    data = data.dropna(subset="Counts").drop_duplicates(ignore_index=True)
    if data.empty:
        raise BadFile(f"{path} has no readings")
    for column in ["Counts", "Temperature", "Humidity", "Lat", "Long"]:
        if not pd.api.types.is_numeric_dtype(data[column]):
            wrong = data.loc[pd.to_numeric(data[column], errors="coerce").isna(), column].dropna()
            raise BadFile(f"{path} has text in the column {column}, such as {wrong.iloc[0]!r}")
    for column in ["Timestamp", "Lat", "Long", "Name"]:
        if data[column].isna().any():
            raise BadFile(f"{path} has {data[column].isna().sum():,} rows without {column}")
    try:
        data["Timestamp"] = read_dates(data["Timestamp"])
    except ValueError as error:
        raise BadFile(f"{path}: {error}") from None
    if (data["Timestamp"] != data["Timestamp"].dt.floor("h")).any():
        raise BadFile(f"{path} has times between full hours; add the counts up per hour first")
    twice = data.duplicated(["Name", "Timestamp"])
    if twice.any():
        row = data[twice].iloc[0]
        raise BadFile(
            f"{path} has {twice.sum():,} rows that repeat a trap and hour with other values, "
            f"such as trap {row['Name']} at {row['Timestamp']}"
        )
    if (data["Counts"] % 1 == 0).all():
        data["Counts"] = data["Counts"].astype(int)
    return to_local_time(data, clock)


def to_local_time(data: pd.DataFrame, clock: str = CLOCK) -> pd.DataFrame:
    """Change `Timestamp` from the time zone `clock` to the local time of each trap.

    Insects follow the day where they are, not the clock of the account. The column `Logged` keeps
    the original time. A trap has the time zone of the village or town nearest to it. The hour that
    moves out of the first or last day of the file is left out, so that no day consists of it alone.
    """
    traps = trap_locations(data).drop_duplicates("Name").set_index("Name")
    zone = data["Name"].map(nearest_places(traps)["Zone"])
    logged = data["Timestamp"]
    local = logged.copy()
    for name, times in logged.groupby(zone):
        # The difference at noon, which exists exactly once on every day.
        noon = times.dt.normalize() + pd.Timedelta(hours=12)
        there = noon.dt.tz_localize(clock).dt.tz_convert(name).dt.tz_localize(None)
        local[times.index] = times + (there - noon)
    first, last = logged.min().normalize(), logged.max().normalize() + pd.Timedelta(days=1)
    inside = (local >= first) & (local < last)
    return data.assign(Timestamp=local, Logged=logged)[inside].reset_index(drop=True)


def clock_note(data: pd.DataFrame, clock: str = CLOCK) -> str:
    """Which traps `to_local_time` moved, or nothing if it moved none."""
    moved = data[data["Timestamp"] != data["Logged"]]
    if moved.empty:
        return ""
    traps = moved.drop_duplicates("Name")
    hours = (traps["Timestamp"] - traps["Logged"]) / pd.Timedelta(hours=1)
    groups = traps.groupby([nearest_places(traps)["Country"], hours.rename("Hours")]).size()
    listed = " and ".join(
        f"{number} trap{'s' if number > 1 else ''} in {country} ({change:+g} h)"
        for (country, change), number in groups.items()
    )
    return (
        f"All times are local. The log keeps the time of {clock.split('/')[-1]}, so the times of "
        f"{listed} are changed to the time there."
    )


def read_dates(column: pd.Series) -> pd.Series:
    """Turn text into times, using one format for the whole column."""
    text = column.astype(str).str.strip()
    for form in ["ISO8601", *(date + time for date in DATES for time in TIMES)]:
        try:
            times = pd.to_datetime(text, format=form)
        except ValueError:
            continue
        if times.dt.tz is not None:
            raise ValueError("the times have a time zone; write them without one, in Athens time")
        return times
    raise ValueError(
        f"cannot read the dates, such as {text.iloc[0]!r}; write them like 2025-06-30 21:00:00"
    )


def drop_readings(data: pd.DataFrame, readings: list[tuple]) -> pd.DataFrame:
    """Leave out (trap, local time) readings, failing if one is not in the data."""
    drop = pd.Series(False, index=data.index)
    for trap, timestamp in readings:
        match = (data["Name"] == trap) & (data["Timestamp"] == pd.Timestamp(timestamp))
        if not match.any():
            raise ValueError(f"No reading for trap {trap} at {timestamp}")
        drop |= match
    return data[~drop]


def select_trap(data: pd.DataFrame, trap) -> pd.DataFrame:
    selected = data[data["Name"].astype(str) == str(trap)]
    if selected.empty:
        raise CannotAnswer(f"Trap {trap} is not in this dataset.")
    return selected


def has_trap(data: pd.DataFrame, trap) -> bool:
    return str(trap) in set(data["Name"].astype(str))


def busiest_trap(data: pd.DataFrame):
    """The trap that caught the most insects from 21:00 to 04:59."""
    night = data[is_night(data)]
    if not night["Counts"].any():
        raise CannotAnswer("No trap in this dataset caught an insect between 21:00 and 04:59.")
    return night.groupby("Name")["Counts"].sum().idxmax()


def looks_like_filler(data: pd.DataFrame) -> pd.Series:
    """Mark days on which a trap has no insects and exactly the same temperature all day.

    Real temperatures always vary, so these rows were probably filled in while the trap was not
    running. That happened in the log, so its days count, not the local ones.
    """
    time = data["Logged"] if "Logged" in data else data["Timestamp"]
    days = data.groupby(["Name", time.dt.normalize()])
    temperature = days["Temperature"]
    return (
        (temperature.transform("max") == temperature.transform("min"))
        & (days["Counts"].transform("max") == 0)
        & (temperature.transform("size") >= 12)
    )


def drop_filler(data: pd.DataFrame) -> tuple[pd.DataFrame, str]:
    """Leave out the days that look like filler, and say how many readings that is."""
    filler = looks_like_filler(data)
    if not filler.any():
        return data, ""
    by_month = filler.groupby(data["Timestamp"].dt.to_period("M")).mean()
    note = (
        f"{filler.mean():.0%} of the readings, and {by_month.max():.0%} of those in "
        f"{by_month.idxmax():%B}, are left out because they look like filler: no insects and "
        "exactly the same temperature all day. Hours without data were filled in that way when the "
        "logs of the traps were merged."
    )
    return data[~filler], note


def filled_in_hours(data: pd.DataFrame) -> pd.Series:
    """True where a trap has no insects and exactly the climate of its reading before."""
    ordered = data.sort_values(["Name", "Timestamp"])
    same = ordered.groupby("Name")[["Temperature", "Humidity"]].diff().eq(0).all(axis=1)
    return (same & ordered["Counts"].eq(0)).reindex(data.index)


def with_reliable_climate(data: pd.DataFrame) -> tuple[pd.DataFrame, str]:
    """Leave out traps whose temperatures cannot be compared, and say which.

    That is less than a week of readings, or one value in more than half of them.
    """
    temperature = data.groupby("Name")["Temperature"]
    short = temperature.size() < 7 * 24
    repeated = temperature.agg(lambda values: values.value_counts().iloc[0] / len(values)) > 0.5
    left_out = short | repeated
    names = ", ".join(map(str, left_out.index[left_out]))
    note = (
        "Left out of the comparison between traps, because they reported for less than a week or "
        "gave the same temperature in more than half of their readings, which points to a stuck "
        f"sensor or filled-in gaps: {names}."
    )
    return data[~data["Name"].map(left_out)], note if names else ""


def sample_traps(data: pd.DataFrame, size: int, seed: int | None = None) -> np.ndarray:
    """Pick trap names at random; the same seed always gives the same traps.

    Traps with less than a week of readings are picked only if there are too few others.
    """
    names = np.asarray(data["Name"].unique())
    names = names[np.random.RandomState(seed).permutation(len(names))]
    short = data["Name"].value_counts()[names].to_numpy() < 7 * 24
    return np.concatenate([names[~short], names[short]])[:size]


def trap_locations(data: pd.DataFrame) -> pd.DataFrame:
    return data[["Name", "Lat", "Long"]].drop_duplicates().reset_index(drop=True)


def daily_counts(data: pd.DataFrame) -> pd.DataFrame:
    """Total catch per trap and calendar day."""
    day = data["Timestamp"].dt.normalize().rename("Date")
    return data.groupby(["Name", day])["Counts"].sum().reset_index()


def weekly_groups(data: pd.DataFrame) -> list:
    """Group keys for trap and ISO week; the ISO year keeps seasons apart."""
    iso = data["Timestamp"].dt.isocalendar()
    return ["Name", iso["year"].rename("Year"), iso["week"].rename("Week")]


def day_and_month(time: pd.Timestamp) -> str:
    return f"{time.day} {time:%B}"


def is_night(data: pd.DataFrame) -> pd.Series:
    """The hours from 21:00 up to and including 04:00, when moths fly."""
    hour = data["Timestamp"].dt.hour
    return (hour >= 21) | (hour <= 4)


def evening_of(timestamps: pd.Series) -> pd.Series:
    """The date on which the night began: hours after midnight belong to the evening before."""
    return (timestamps - pd.Timedelta(hours=12)).dt.normalize()


def _night_hours(data: pd.DataFrame) -> pd.DataFrame:
    """Readings from 18:00 to 06:59 with the Night they belong to."""
    hour = data["Timestamp"].dt.hour
    night = data[(hour >= 18) | (hour <= 6)]
    return night.assign(Night=evening_of(night["Timestamp"]))


def one_hour_nights(data: pd.DataFrame, share: float = 0.6, min_traps: int = 10) -> list:
    """Nights on which one hour holds most insects of the whole network.

    Moths fly for hours, so on such nights the other hours were not recorded properly.
    """
    night = _night_hours(data)
    catching = night[night["Counts"] > 0].groupby("Night")["Name"].nunique()
    by_hour = night.groupby(["Night", night["Timestamp"].dt.hour])["Counts"].sum().unstack()
    lopsided = by_hour.max(axis=1) > share * by_hour.sum(axis=1)
    return [day for day in by_hour.index[lopsided] if catching.get(day, 0) >= min_traps]


def one_hour_note(data: pd.DataFrame) -> list[str]:
    nights = one_hour_nights(data)
    if not nights:
        return []
    days = ", ".join(f"{day.day} {day:%B %Y}" for day in nights)
    return [
        f"Left out: the night{'s' * (len(nights) > 1)} of {days}. Nearly all insects of the whole "
        "network were logged in a single hour then, so the other hours are probably missing."
    ]


def nightly_catch(data: pd.DataFrame, min_hours: int = 10) -> pd.DataFrame:
    """Insects per night, 18:00 to 06:59, with a row per night and a column per trap.

    A night with fewer than `min_hours` hours of readings is empty, and so are `one_hour_nights`.
    An hour with no insects and the temperature and humidity of the hour before was filled in, so
    it is not a reading.
    """
    data = data.sort_values(["Name", "Timestamp"])
    before = data.groupby("Name")[["Timestamp", "Temperature", "Humidity"]].shift()
    filled_in = (
        (data["Counts"] == 0)
        & (data["Temperature"] == before["Temperature"])
        & (data["Humidity"] == before["Humidity"])
        & (data["Timestamp"] - before["Timestamp"] == pd.Timedelta(hours=1))
    )
    catch = _night_hours(data[~filled_in]).groupby(["Night", "Name"])["Counts"]
    catch = catch.agg(["sum", "size"])
    table = catch["sum"].where(catch["size"] >= min_hours).unstack()
    table.loc[table.index.isin(one_hour_nights(data))] = np.nan
    return table.dropna(axis=1, how="all").asfreq("D")


def steady_traps(nights: pd.DataFrame, min_nights: int = 30, min_catch: int = 30) -> pd.DataFrame:
    """The columns of `nightly_catch` with enough nights and insects to show a pattern."""
    return nights.loc[:, (nights.count() >= min_nights) & (nights.sum() >= min_catch)]


def distances_km(a: pd.DataFrame, b: pd.DataFrame) -> np.ndarray:
    """Distance between every place in `a` (rows) and every place in `b` (columns)."""
    lat_a, long_a, lat_b, long_b = (
        np.radians(places[column].to_numpy(float))
        for places in (a, b)
        for column in ("Lat", "Long")
    )
    half = (
        np.sin((lat_a[:, None] - lat_b) / 2) ** 2
        + np.cos(lat_a[:, None]) * np.cos(lat_b) * np.sin((long_a[:, None] - long_b) / 2) ** 2
    )
    return 2 * 6371 * np.arcsin(np.sqrt(half))
