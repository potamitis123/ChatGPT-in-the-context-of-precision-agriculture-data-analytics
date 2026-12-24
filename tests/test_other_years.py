"""The questions must also work for seasons, networks and trap names they were not written for."""

import numpy as np
import pandas as pd
import pytest

from trap_analytics.answer import CannotAnswer
from trap_analytics.questions import QUESTIONS


def season(start: str, days: int, places: dict, rate: float = 1.5) -> pd.DataFrame:
    """Made-up hourly readings; `places` maps the name of a trap to its latitude and longitude."""
    noise = np.random.default_rng(3)
    time = pd.date_range(start, periods=24 * days, freq="h")
    warmth = np.sin((time.hour - 9) / 24 * 2 * np.pi)
    night = (time.hour >= 21) | (time.hour <= 4)
    return pd.concat(
        [
            pd.DataFrame(
                {
                    "Timestamp": time,
                    "Counts": noise.poisson(rate * noise.gamma(1, 1, len(time))) * night,
                    "Temperature": 24 + 8 * warmth + noise.normal(0, 1, len(time)),
                    "Humidity": 60 - 20 * warmth + noise.normal(0, 2, len(time)),
                    "Lat": lat,
                    "Long": long,
                    "Name": name,
                }
            )
            for name, (lat, long) in places.items()
        ],
        ignore_index=True,
    )


GREEK = {f"GR-{n}": (39.3 + 0.004 * n**1.3, 22.1 + 0.03 * n) for n in range(12)}
SPANISH = {f"ES-{n}": (37.2 + 0.05 * n, -5.9 + 0.02 * n) for n in range(6)}


def with_empty_cells() -> pd.DataFrame:
    data = season("2027-05-01", 45, GREEK)
    data.loc[::50, ["Temperature", "Humidity"]] = np.nan
    return data


SEASONS = {
    "text names": lambda: season("2027-05-01", 70, GREEK),
    "outside Greece": lambda: season("2028-06-15", 50, SPANISH),
    "over New Year": lambda: season("2027-12-01", 60, SPANISH),
    "first five days": lambda: season("2027-06-01", 5, GREEK),
    "two traps": lambda: season("2027-06-01", 21, dict(list(GREEK.items())[:2])),
    "one trap": lambda: season("2027-06-01", 21, {"only": (39.6, 22.4)}),
    "no insects": lambda: season("2027-06-01", 21, GREEK, rate=0),
    "empty cells": with_empty_cells,
}


@pytest.mark.parametrize("name", SEASONS)
def test_every_question_answers_or_says_why_not(name):
    data = SEASONS[name]()
    other = season("2026-06-01", 60, GREEK)
    for question in QUESTIONS.values():
        extra = {"other": other} if question.compares_seasons else {}
        try:
            answer = question.answer(data, **extra)
        except CannotAnswer:
            continue
        text = " ".join([answer.text, *answer.notes, *answer.figures])
        assert "nan" not in text.lower().replace("finance", ""), question.id
        for figure in answer.figures.values():
            assert figure.to_json()


def test_traps_that_the_question_names_are_replaced():
    data = season("2027-06-01", 21, GREEK)
    busiest = data.groupby("Name")["Counts"].sum().idxmax()
    alone = QUESTIONS["CQ4"].answer(data)
    assert alone.text.startswith(f"Trap {busiest} has")
    assert "names trap 213, which is not in this dataset" in alone.notes[0]
    pair = QUESTIONS["CQ5"].answer(data)
    number = int(busiest.split("-")[1])
    neighbours = {f"GR-{number - 1}", f"GR-{number + 1}"}
    assert {*pair.tables["Comparison"]["Trap"]} - {busiest} <= neighbours
    assert "both are not in this dataset" in pair.notes[0]


def test_a_trap_can_be_chosen_as_text_or_number(traps):
    named = traps.assign(Name=traps["Name"].astype(str))
    for data, trap in [(traps, "302"), (named, 302)]:
        assert QUESTIONS["CQ4"].answer(data, trap=trap).text.startswith("Trap 302 has")
    assert "names" not in " ".join(QUESTIONS["CQ5"].answer(named).notes)


def test_larissa_needs_traps_nearby():
    with pytest.raises(CannotAnswer, match="No trap is near Larissa"):
        QUESTIONS["CQ7"].answer(season("2027-06-01", 21, SPANISH))


def test_humidity_beyond_100_percent_is_a_sensor_error(traps):
    data = traps.copy()
    assert "100" not in "".join(QUESTIONS["CQ8"].answer(data).tables["By humidity"].iloc[:, 0])
    data.loc[data["Timestamp"].dt.hour == 23, "Humidity"] = 104.0
    data.loc[data["Timestamp"].dt.hour == 22, "Humidity"] = 100.0
    answer = QUESTIONS["CQ8"].answer(data)
    assert answer.tables["By humidity"].iloc[-1, 0] == "90–100"
    assert any(note.startswith("168 night readings have a humidity") for note in answer.notes)
