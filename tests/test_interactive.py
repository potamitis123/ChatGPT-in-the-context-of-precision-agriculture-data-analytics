import numpy as np
import pandas as pd
import pytest

from trap_analytics.interactive import FACES, bar_chart, borders, color_ticks, save, step_by_step
from trap_analytics.questions import QUESTIONS, cq2, cq10, cq11, cq13


def chart():
    scene = {"xaxis": {}, "yaxis": {}, "aspectratio": {"x": 1, "y": 1, "z": 1}}
    return bar_chart([3, 5], [1, 2], [10, 80], [[3], [5]], "%{customdata[0]}", scene, (-45, 30))


def test_every_bar_has_its_place_height_and_one_colour():
    mesh = chart().data[0]
    corners = pd.DataFrame({"x": mesh.x, "y": mesh.y, "z": mesh.z, "color": mesh.intensity})
    bars = corners.groupby(np.repeat([0, 1], 8))
    assert bars["x"].mean().tolist() == pytest.approx([3, 5])
    assert bars["y"].mean().tolist() == pytest.approx([1, 2])
    assert bars["z"].max().tolist() == [10, 80]
    assert bars["color"].nunique().tolist() == [1, 1]
    assert mesh.cmax == pytest.approx(mesh.intensity.max())


def test_animation_ends_with_all_bars():
    figure = step_by_step(chart(), [1, 2], ["first", "second"])
    assert figure.layout.meta["triangles"] == [len(FACES), 2 * len(FACES)]
    assert len(figure.data[0].i) == 2 * len(FACES)
    assert figure.layout.annotations[0].text == "second"


def test_colour_ticks_stay_below_the_highest_bar():
    assert color_ticks(1573)["ticktext"][-1] == "1,000"
    assert color_ticks(1)["ticktext"] == ["0", "1"]


def test_saved_chart_loads_nothing_from_the_internet(tmp_path):
    save({"</script>One bar": chart()}, tmp_path / "chart.html")
    page = (tmp_path / "chart.html").read_text(encoding="utf-8")
    assert "drawFigure" in page and "<script src" not in page and "<link" not in page
    assert "</script>One bar" not in page


def test_heat_is_the_catch_at_a_trap_and_fades_with_distance():
    trap = pd.DataFrame({"Lat": [39.0], "Long": [22.0], "Counts": [1000]})
    long, y, grid = cq2.catch_nearby(trap, reach_km=30)
    assert grid.max() == pytest.approx(1000, rel=0.02)
    row = grid[grid.max(axis=1).argmax()]
    km = (long - 22) * 111.32 * np.cos(np.radians(39))
    assert np.interp(30, km, row) == pytest.approx(1000 * np.exp(-2), rel=0.05)


def test_traps_are_put_in_the_right_region():
    places = {
        "Thessaly": (39.64, 22.42), "Attica": (38.05, 23.80), "Crete": (35.30, 25.10),
        "Central Macedonia": (40.70, 22.90), "": (42.70, 23.32),
    }  # fmt: skip
    traps = pd.DataFrame(places.values(), columns=["Lat", "Long"])
    assert cq10.region_of(traps).fillna("").tolist() == list(places)


def test_no_border_runs_across_the_whole_map():
    for ring in borders()["land"]:
        assert np.abs(np.diff(np.array(ring)[:, 0])).max() < 180


def test_region_colours_end_at_the_highest_region(traps):
    answer = QUESTIONS["CQ10"].answer(traps)
    (figure,) = answer.figures.values()
    marker = next(trace.marker for trace in figure.data if trace.marker.showscale)
    highest = answer.tables["Catch per region"]["Insects"].max()
    assert marker.cmax == pytest.approx(np.log10(highest + 1))


def test_temperatures_are_rounded_with_halves_going_up():
    assert cq11.to_bins(pd.Series([20.5, 21.5, 21.49])).tolist() == [21, 22, 21]


def test_hours_after_midnight_belong_to_the_evening_before(traps):
    nights = cq13.catch_by_night(traps)
    first = traps[traps["Timestamp"].between("2023-06-01 18:00", "2023-06-02 06:00")]
    assert nights.loc[nights["Night"] == "2023-06-01", "Counts"].sum() == first["Counts"].sum()


@pytest.mark.parametrize("question", ["CQ11", "CQ12"])
def test_bar_charts_rotate(traps, question):
    bars, flat = QUESTIONS[question].answer(traps).figures.values()
    assert bars.layout.meta["animation"] == "rotate"
    # The view from above shows the same bars in the same colours.
    (above,) = flat.data
    shown = np.array(above.customdata, float)
    assert np.nansum(shown) == bars.data[0].customdata[::8, 2].sum()
    assert above.zmax == pytest.approx(bars.data[0].cmax)
