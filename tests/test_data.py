import pandas as pd
import pytest

from trap_analytics.data import (
    GREECE,
    ITALY,
    BadFile,
    clock_note,
    drop_filler,
    drop_readings,
    is_night,
    load_counts,
    looks_like_filler,
    sample_traps,
    with_reliable_climate,
)


@pytest.mark.parametrize(
    "date_format",
    ["%Y-%m-%d %H:%M:%S", "%d-%b-%Y %H:%M:%S", "%d/%m/%Y %H:%M", "%d.%m.%Y %H:%M", "%Y-%m-%dT%H"],
)
def test_load_reads_the_dates_of_any_year(traps, tmp_path, date_format):
    # From 1 May on: "May" is also a full month name, and 1/5 could be the fifth of January.
    greek = GREECE.select(traps)
    later = greek.assign(Timestamp=greek["Timestamp"] + pd.DateOffset(years=4, days=-31))
    later.to_csv(tmp_path / "t.csv", index=False, date_format=date_format)
    loaded = load_counts(tmp_path / "t.csv")
    assert loaded["Timestamp"].min() == pd.Timestamp("2027-05-01")
    assert (loaded["Timestamp"] == later["Timestamp"]).all()


def test_load_skips_empty_counts_and_repeated_rows(traps, tmp_path):
    greek = GREECE.select(traps)
    data = greek.astype({"Counts": object})
    data.loc[:4, "Counts"] = None
    data.loc[5:9, ["Temperature", "Humidity"]] = None
    pd.concat([data, data.tail(3)]).to_csv(tmp_path / "t.csv", index=False)
    loaded = load_counts(tmp_path / "t.csv")
    assert len(loaded) == len(greek) - 5
    assert loaded["Counts"].dtype == int
    assert loaded["Temperature"].isna().sum() == 5


@pytest.mark.parametrize(
    ("change", "message"),
    [
        ({"Timestamp": "06/31/2027 21:00"}, "cannot read the dates"),
        ({"Timestamp": "2027-06-01T21:00Z"}, "time zone"),
        ({"Timestamp": "2027-06-01 21:10"}, "between full hours"),
        ({"Lat": None}, "4,032 rows without Lat"),
        ({"Temperature": "warm"}, "text in the column Temperature, such as 'warm'"),
        ({"Timestamp": "2027-06-01 21:00"}, "repeat a trap and hour"),
        ({"Counts": None}, "no readings"),
    ],
)
def test_load_explains_what_is_wrong(traps, tmp_path, change, message):
    traps.assign(**change).to_csv(tmp_path / "t.csv", index=False)
    with pytest.raises(BadFile, match=message):
        load_counts(tmp_path / "t.csv")


PLACES = {
    "Larissa": (39.64, 22.42),
    "Seville": (37.39, -5.99),
    "Bologna": (44.49, 11.34),
    "Bucharest": (44.43, 26.10),
}


def logged_in_athens(start="2023-06-01", days=3) -> pd.DataFrame:
    """Traps whose moths come from 21:00 to 04:59 local time, logged with the time of Athens."""
    frames = []
    for name, (lat, long) in PLACES.items():
        logged = pd.Series(pd.date_range(start, periods=24 * days, freq="h"))
        local = logged - pd.Timedelta(hours=1 if name in ("Seville", "Bologna") else 0)
        night = (local.dt.hour >= 21) | (local.dt.hour <= 4)
        frames.append(
            pd.DataFrame(
                {"Timestamp": logged, "Counts": night.astype(int),
                 "Temperature": 20.0 + logged.index, "Humidity": 50.0,
                 "Lat": lat, "Long": long, "Name": name}
            )
        )  # fmt: skip
    return pd.concat(frames, ignore_index=True)


# In March and October the clocks change, on the same night in all four countries.
@pytest.mark.parametrize("start", ["2023-06-01", "2025-03-29", "2027-10-30"])
def test_every_trap_gets_its_local_time(tmp_path, start):
    logged_in_athens(start).to_csv(tmp_path / "t.csv", index=False)
    data = load_counts(tmp_path / "t.csv")
    hours = (data["Logged"] - data["Timestamp"]).dt.total_seconds() / 3600
    assert hours.groupby(data["Name"]).unique().map(list).to_dict() == {
        "Larissa": [0], "Bucharest": [0], "Seville": [1], "Bologna": [1],
    }  # fmt: skip
    # All insects now fall in the night, and none did so only by the clock of the account.
    assert (is_night(data) == data["Counts"].eq(1)).all()
    assert data["Timestamp"].min() == pd.Timestamp(start)
    assert clock_note(data) == (
        "All times are local. The log keeps the time of Athens, so the times of 1 trap in Italy "
        "(-1 h) and 1 trap in Spain (-1 h) are changed to the time there."
    )


def test_a_log_kept_elsewhere_and_a_greek_network(tmp_path):
    logged_in_athens().to_csv(tmp_path / "t.csv", index=False)
    madrid = load_counts(tmp_path / "t.csv", clock="Europe/Madrid")
    assert set(madrid.loc[madrid["Timestamp"] != madrid["Logged"], "Name"]) == {
        "Larissa", "Bucharest",
    }  # fmt: skip
    # The last logged hour is midnight in Greece, and so belongs to a day that is not in the file.
    assert madrid["Timestamp"].max() == pd.Timestamp("2023-06-03 23:00")
    assert clock_note(GREECE.select(load_counts(tmp_path / "t.csv"))) == ""


def test_filler_is_found_by_the_days_of_the_log(tmp_path):
    data = logged_in_athens()
    second = data["Timestamp"].dt.day == 2
    data.loc[second, ["Counts", "Temperature"]] = 0, 25.0
    data.to_csv(tmp_path / "t.csv", index=False)
    kept, _ = drop_filler(load_counts(tmp_path / "t.csv"))
    assert not (kept["Logged"].dt.day == 2).any()


def test_load_names_missing_columns(traps, tmp_path):
    traps.drop(columns=["Lat", "Counts"]).to_csv(tmp_path / "t.csv", index=False)
    with pytest.raises(ValueError, match="Counts, Lat"):
        load_counts(tmp_path / "t.csv")


def test_regions(traps):
    assert set(ITALY.select(traps)["Name"]) == {400}
    assert set(GREECE.select(traps)["Name"]) == {213, 217, 300, 301, 302}


def test_drop_readings_removes_only_what_is_named(traps):
    assert len(drop_readings(traps, [(213, "2023-06-02 03:00")])) == len(traps) - 1
    with pytest.raises(ValueError, match="No reading for trap 999"):
        drop_readings(traps, [(999, "2023-06-02 03:00")])


def test_same_seed_picks_the_same_traps(traps):
    assert list(sample_traps(traps, 3, seed=1)) == list(sample_traps(traps, 3, seed=1))


def test_short_lived_traps_are_picked_last(traps):
    first = sample_traps(traps, 1, seed=1)[0]
    start = traps["Timestamp"].min()
    data = traps[(traps["Name"] != first) | (traps["Timestamp"] < start + pd.Timedelta(days=3))]
    picked = sample_traps(data, 99, seed=1)
    assert len(picked) == traps["Name"].nunique()
    assert picked[-1] == first


def test_filler_is_a_constant_day_without_insects(traps):
    data = traps.copy()
    first_two_days = data["Timestamp"] < "2023-06-03"
    data.loc[first_two_days & data["Name"].isin([213, 300]), "Temperature"] = 20.0
    # Trap 213 still caught insects on those days, so only trap 300 looks filled in.
    assert data[looks_like_filler(data)].groupby("Name").size().to_dict() == {300: 48}
    kept, note = drop_filler(data)
    assert len(kept) == len(data) - 48
    assert note.startswith("1% of the readings, and 1% of those in June,")
    assert drop_filler(traps)[1] == ""


def test_stuck_and_short_lived_sensors_are_left_out(traps):
    data = traps.copy()
    data.loc[data["Name"] == 300, "Temperature"] = 5.12
    late = (data["Name"] == 301) & (data["Timestamp"] > pd.Timestamp("2023-06-05"))
    reliable, note = with_reliable_climate(data[~late])
    assert set(reliable["Name"]) == {213, 217, 302, 400}
    assert note.endswith("300, 301.")
