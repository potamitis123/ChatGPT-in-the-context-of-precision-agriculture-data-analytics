"""The questions that support a decision in the field, CQ14 to CQ18."""

import numpy as np
import pandas as pd
import pytest

from trap_analytics.answer import CannotAnswer
from trap_analytics.data import distances_km, nightly_catch, one_hour_nights
from trap_analytics.questions import QUESTIONS, cq14, cq15, cq16, cq17, cq18

NIGHTS = pd.date_range("2023-06-01", periods=6)


def network(year: int, rates, waves=("06-20", "07-28")) -> pd.DataFrame:
    """Traps around Larissa that catch more around the given dates."""
    time = pd.date_range(f"{year}-06-01", f"{year}-08-31 23:00", freq="h")
    flying = (time.hour >= 21) | (time.hour <= 4)
    season = 0.2 + sum(
        np.exp(-(((time - pd.Timestamp(f"{year}-{wave}")).days / 5.0) ** 2)) for wave in waves
    )
    noise = np.random.default_rng(year)
    return pd.concat(
        [
            pd.DataFrame(
                {
                    "Timestamp": time,
                    "Counts": noise.poisson(rate * season) * flying,
                    "Temperature": 26 + noise.normal(0, 1, len(time)),
                    "Humidity": 60 + noise.normal(0, 2, len(time)),
                    "Lat": 39.4 + 0.04 * (number % 5),
                    "Long": 22.2 + 0.05 * (number // 5),
                    "Name": number,
                }
            )
            for number, rate in enumerate(rates)
        ],
        ignore_index=True,
    )


@pytest.fixture(scope="module")
def season():
    return network(2023, np.linspace(1, 8, 20))


@pytest.mark.parametrize("question", ["CQ14", "CQ15", "CQ16", "CQ17", "CQ18"])
def test_every_question_is_answered_with_evidence(question, season):
    other = {"other": network(2024, np.linspace(8, 1, 20))} if question == "CQ18" else {}
    answer = QUESTIONS[question].answer(season, **other)
    assert answer.text.endswith(".")
    assert "nan" not in " ".join([answer.text, *answer.notes])
    assert answer.figures
    assert all(len(table) for table in answer.tables.values())


def test_a_night_runs_from_evening_to_morning(traps):
    trap = traps[traps["Name"] == 213]
    night = trap["Timestamp"].between("2023-06-10 18:00", "2023-06-11 06:59")
    nights = nightly_catch(traps)
    assert nights.loc["2023-06-10", 213] == trap.loc[night, "Counts"].sum()
    assert np.isnan(nights.loc["2023-05-31", 213])  # only seven hours before the data starts


def test_a_night_with_filled_in_hours_is_empty(traps):
    data = traps[traps["Name"] == 213].reset_index(drop=True).copy()
    filled = data["Timestamp"].between("2023-06-10 19:00", "2023-06-10 23:00")
    before = data.loc[data["Timestamp"] == "2023-06-10 18:00", ["Temperature", "Humidity"]]
    data.loc[filled, ["Counts", "Temperature", "Humidity"]] = [0, *before.iloc[0]]
    nights = nightly_catch(data)[213]
    assert np.isnan(nights["2023-06-10"])
    assert nights["2023-06-11"] > 0


def test_nights_logged_in_a_single_hour_are_left_out(season):
    data = season.copy()
    night = data["Timestamp"].between("2023-07-10 12:00", "2023-07-11 11:00")
    data.loc[night, "Counts"] = 0
    data.loc[data["Timestamp"] == "2023-07-11 00:00", "Counts"] = 9
    assert one_hour_nights(season) == []
    assert one_hour_nights(data) == [pd.Timestamp("2023-07-10")]
    assert nightly_catch(data).loc["2023-07-10"].isna().all()
    assert "10 July 2023" in " ".join(QUESTIONS["CQ15"].answer(data).notes)


def test_distances():
    athens = pd.DataFrame({"Lat": [37.98], "Long": [23.73]})
    thessaloniki = pd.DataFrame({"Lat": [40.64], "Long": [22.94]})
    assert distances_km(athens, thessaloniki)[0, 0] == pytest.approx(303, abs=3)


def test_an_alert_needs_nights_in_a_row():
    nights = pd.DataFrame(
        {
            "alternating": [9, 0, 9, 0, 9, 0],
            "twice": [0, 7, 7, 0, 8, 9],
            "gap": [0, 9, np.nan, 9, 0, 0],
            "from the start": [9, 9, 9, 0, 0, 0],
        },
        index=NIGHTS,
    )
    first = cq14.first_alerts(cq14.on_alert(nights, 7))
    assert list(first.index) == ["twice", "from the start"]
    assert first["First alert"].tolist() == [NIGHTS[2], NIGHTS[1]]
    assert first["Separate alerts"].tolist() == [2, 1]
    assert first["Nights on alert"].tolist() == [2, 2]
    assert first["From the start"].tolist() == [False, True]


def test_action_level_can_be_changed(season):
    low, high = (QUESTIONS["CQ14"].answer(season, level=level) for level in (3, 60))
    count = [int(answer.text.split()[0]) for answer in (low, high)]
    assert count[0] > count[1] > 0
    chart = list(high.figures.values())[0]
    assert [button.label for button in chart.layout.updatemenus[0].buttons][-1] == "60 moths"


def test_unknown_nights_ahead_are_not_counted_as_quiet():
    nights = pd.DataFrame({1: [1.0] * 4 + [np.nan] * 6 + [0.0] * 10}, index=range(20))
    nights = nights.rename_axis("Night").rename_axis("Name", axis=1)
    cases = cq15.outlook(nights, level=7, look_back=3, look_ahead=5)
    assert 2 not in cases.index.get_level_values("Night")  # all five nights ahead are unknown
    assert (cases["Followed"] == 0).all()


def test_a_high_catch_ahead_is_found():
    nights = pd.DataFrame({1: [0.0] * 6 + [9.0] + [0.0] * 8}, index=range(15))
    nights = nights.rename_axis("Night").rename_axis("Name", axis=1)
    followed = cq15.outlook(nights, level=7, look_back=3, look_ahead=5)["Followed"].droplevel(1)
    assert followed[followed == 1].index.tolist() == [2, 3, 4, 5]


def test_generation_is_counted_in_day_degrees():
    warmth = pd.Series(10.0, index=pd.date_range("2023-06-01", periods=80))
    peak = pd.Timestamp("2023-06-05")
    assert cq16.one_generation_after(peak, warmth) == peak + pd.Timedelta(days=61)
    # Beyond the last reading the last two weeks set the pace.
    late = pd.Timestamp("2023-08-09")
    assert cq16.one_generation_after(late, warmth) == late + pd.Timedelta(days=61)


def test_waves_are_found_where_they_are(season):
    answer = QUESTIONS["CQ16"].answer(season)
    table = answer.tables["Peaks and forecast"]
    assert set(table["Region"]) == {"Thessaly"}
    off = pd.to_datetime(table["Peak"]).to_numpy() - np.array(
        ["2023-06-20", "2023-07-28"], dtype="datetime64[D]"
    )
    assert (abs(off) <= np.timedelta64(3, "D")).all()


def test_neighbours_that_agree_and_disagree():
    index = pd.date_range("2023-06-01", periods=40)
    busy = np.tile([9.0] * 5 + [0.0] * 5, 4)
    nights = pd.DataFrame({name: busy for name in range(6)}, index=index)
    nights[5] = 9 - busy  # the opposite of the others, and the only one far away
    distance = np.full((6, 6), 0.5)
    distance[5, :] = distance[:, 5] = 15
    table = cq17.agreement(nights, distance, level=7).set_index("Distance (km)")
    same, other = table.columns[:2]
    assert (table.loc["0 to 1", same], table.loc["0 to 1", other]) == (100, 0)
    assert table.loc["0 to 1", "Pairs"] == 10
    assert table.loc["0 to 1", "Typical ratio of average catch"] == 1


def test_more_traps_give_a_smaller_error(season):
    error = cq17.error_with(nightly_catch(season))
    assert error.is_monotonic_decreasing


def test_the_plot_of_that_error_explains_itself(season):
    answer = QUESTIONS["CQ17"].answer(season)
    title = "How far off is the Thessaly average if you use only a few traps?"
    meta = answer.figures[title].layout.meta
    assert "all 20 regular traps in Thessaly" in meta["about"]
    assert meta["kind"] == "fixed"


def test_hot_spots_that_repeat_and_that_do_not(season):
    rates = np.linspace(1, 8, 20)
    same = QUESTIONS["CQ18"].answer(season, other=network(2024, rates), max_km=1)
    assert same.text.startswith("Largely")
    shuffled = np.random.default_rng(1).permutation(rates)
    mixed = cq18.answer(network(2024, shuffled), other=season, max_km=1)
    assert not mixed.text.startswith("Largely")
    # The earlier season comes first, whichever is passed first.
    assert "traps of 2023" in mixed.text


def test_says_what_is_missing(traps):
    with pytest.raises(CannotAnswer, match="only one was given"):
        QUESTIONS["CQ18"].answer(traps)
    with pytest.raises(CannotAnswer, match="No Greek region has 10 traps"):
        QUESTIONS["CQ16"].answer(traps)
