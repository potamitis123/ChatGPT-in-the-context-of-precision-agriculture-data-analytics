import numpy as np
import pandas as pd
import pytest

from trap_analytics.data import distances_km
from trap_analytics.places import _places, kilometres, nearest_places, place_labels
from trap_analytics.questions import QUESTIONS


def at(*positions) -> pd.DataFrame:
    return pd.DataFrame(positions, columns=["Lat", "Long"])


def test_labels_name_the_place_the_region_and_the_country():
    labels = place_labels(at((39.6, 22.0667), (39.65, 22.42), (45.98, 20.77)))
    assert labels == [
        "Farkadona, Trikala, Greece (under 1 km)",
        # The town has the same name as its region.
        "Larissa, Greece (2 km)",
        "Lovrin, Timiș, Romania (1 km)",
    ]


def test_nearest_place_is_the_closest_of_all():
    rng = np.random.default_rng(0)
    traps = at(*zip(rng.uniform(35, 47, 20), rng.uniform(-7, 28, 20), strict=True))
    places = _places()[0]
    near = places[places["Lat"].between(25, 57) & places["Long"].between(-20, 42)]
    distances = distances_km(traps, near)
    found = nearest_places(traps)
    assert found["Distance"].to_numpy() == pytest.approx(distances.min(axis=1), abs=1e-6)
    assert found["Place"].tolist() == near["Place"].iloc[distances.argmin(axis=1)].tolist()


def test_distance_in_words():
    assert [kilometres(value) for value in (0.4, 1.2, 12.7)] == ["under 1 km", "1 km", "13 km"]


def test_q1_and_cq1_show_the_nearest_place(traps):
    extremes = QUESTIONS["Q1"].answer(traps).tables["Extremes"]
    assert extremes["Nearest place"].tolist() == place_labels(extremes)
    answer = QUESTIONS["CQ1"].answer(traps)
    table = answer.tables["Trap locations"]
    assert table["Nearest place"].tolist() == place_labels(table)
    marks = answer.figures["Every trap location"].data[-1]
    first = nearest_places(table).iloc[0]
    assert list(marks.customdata[0][2:]) == [
        f"{kilometres(first['Distance'])} from {first['Place']}",
        first["Area"],
    ]
