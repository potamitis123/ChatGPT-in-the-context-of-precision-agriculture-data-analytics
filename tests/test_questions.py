import numpy as np
import pandas as pd
import pytest

from trap_analytics.answer import CannotAnswer
from trap_analytics.data import daily_counts
from trap_analytics.questions import QUESTIONS, cq5, cq7, cq8, q2, q5, q7

# These need more traps or a second season, see test_decisions.py.
NEEDS_NETWORK = {"CQ15", "CQ16", "CQ17", "CQ18"}


@pytest.mark.parametrize(
    "question",
    [question for question in QUESTIONS.values() if question.id not in NEEDS_NETWORK],
    ids=lambda question: question.id,
)
def test_every_question_is_answered_with_evidence(question, traps):
    answer = question.answer(traps)
    assert answer.text.endswith(".")
    assert "nan" not in answer.text
    assert answer.tables
    assert all(len(table) for table in answer.tables.values())


def set_count(data, trap, time, count):
    data = data.copy()
    data.loc[(data["Name"] == trap) & (data["Timestamp"] == time), "Counts"] = count
    return data


def test_q1_finds_a_lone_peak_and_flags_it(traps):
    answer = QUESTIONS["Q1"].answer(set_count(traps, 301, "2023-06-10 14:00", 500))
    highest = answer.tables["Extremes"].iloc[0]
    assert (highest["Trap"], highest["Insects"]) == (301, 500)
    assert highest["When"] == "2023-06-10 14:00"
    assert any("stands alone" in note for note in answer.notes)


def test_q2_finds_neighbours_and_compares_them(traps):
    pairs = q2.adjacent_traps(traps)
    assert pairs[["Trap A", "Trap B"]].to_numpy().tolist() == [[213, 217]]
    assert QUESTIONS["Q2"].answer(traps).text.startswith("No.")

    busier = traps.assign(Counts=traps["Counts"].where(traps["Name"] != 217, traps["Counts"] * 3))
    assert QUESTIONS["Q2"].answer(busier).text.startswith("Yes. Only one pair")


def test_q2_anova_uses_every_reading_when_traps_ran_for_different_times(traps):
    short = traps[(traps["Name"] != 213) | (traps["Timestamp"] < "2023-06-03")]
    pairs = pd.DataFrame({"Trap A": [213, 301], "Trap B": [217, 302]})
    counts = short.groupby("Name")["Counts"]
    a = np.concatenate([counts.get_group(213), counts.get_group(217)])
    b = np.concatenate([counts.get_group(301), counts.get_group(302)])
    grand = np.concatenate([a, b]).mean()
    between = len(a) * (a.mean() - grand) ** 2 + len(b) * (b.mean() - grand) ** 2
    within = ((a - a.mean()) ** 2).sum() + ((b - b.mean()) ** 2).sum()
    expected = between / (within / (len(a) + len(b) - 2))
    assert q2.anova_between_pairs(short, pairs).statistic == pytest.approx(expected)


def test_q2_leaves_out_pairs_that_never_ran_together(traps):
    early, late = traps["Timestamp"] < "2023-06-15", traps["Timestamp"] >= "2023-06-15"
    apart = traps[
        ((traps["Name"] == 213) & early) | ((traps["Name"] == 217) & late) | (traps["Name"] == 300)
    ]
    with pytest.raises(CannotAnswer, match="ran together"):
        QUESTIONS["Q2"].answer(apart)


def test_q5_compares_months_over_the_traps_that_ran_in_both(traps):
    july = traps.assign(Timestamp=traps["Timestamp"] + pd.Timedelta(days=30))
    data = pd.concat([traps[traps["Name"] == 302], july])
    monthly = q5.by_month(daily_counts(data))
    assert monthly["Traps running"].tolist() == [1, 6]
    assert monthly["Number of steady traps"].tolist() == [1, 1]
    only_302 = july.loc[july["Name"] == 302, "Counts"].sum() / 28
    assert monthly["Steady traps"].iloc[1] == pytest.approx(only_302)


def test_q5_does_not_draw_a_line_across_missing_days(traps):
    gap = traps["Timestamp"].between("2023-06-10", "2023-06-14 23:00")
    figures = QUESTIONS["Q5"].answer(traps[~gap], n_traps=1, seed=0).figures
    line = list(figures.values())[1].data[0]
    assert np.isnan(np.array(line.y, float)).sum() == 5
    assert not line.connectgaps


def test_q3_boxes_hold_the_middle_half(traps):
    (figure,) = QUESTIONS["Q3"].answer(traps, n_traps=2).figures.values()
    box = figure.data[0]
    values = traps.loc[traps["Name"] == int(box.x[0].removeprefix("Trap ")), "Temperature"]
    assert values.between(box.q1[0], box.q3[0]).mean() == pytest.approx(0.5, abs=0.02)
    assert box.lowerfence[0] >= values.min() and box.upperfence[0] <= values.max()


def test_cq6_says_which_day_was_filled_in(traps):
    assert not any("stripe" in note for note in QUESTIONS["CQ6"].answer(traps).notes)
    data = traps.copy()
    day = data["Timestamp"].dt.normalize() == "2023-06-10"
    data.loc[day, ["Counts", "Temperature", "Humidity"]] = 0, 20.0, 60.0
    (note,) = [note for note in QUESTIONS["CQ6"].answer(data).notes if "stripe" in note]
    assert "10 June" in note


@pytest.mark.parametrize(
    "question", ["Q3", "Q4", "Q5", "Q6", "Q7", *(f"CQ{n}" for n in range(4, 10))]
)
def test_every_chart_has_the_shared_look_and_a_hover_label(question, traps):
    for figure in QUESTIONS[question].answer(traps).figures.values():
        assert figure.layout.meta["kind"] in ("chart", "fixed")
        assert figure.layout.height
        assert any(trace.hovertemplate for trace in figure.data)


def test_q6_ignores_traps_with_only_a_few_days(traps):
    brief = (traps["Name"] == 400) & (traps["Timestamp"] >= "2023-06-04")
    assert 400 not in QUESTIONS["Q6"].answer(traps[~brief]).tables["All traps"]["Trap"].tolist()


def test_q7_heatmap_covers_every_day_and_insect(traps):
    activity = q7.activity_by_hour_and_day(traps)
    # 28 days from midnight to midnight touch 29 stretches from 21:00 to 21:00.
    assert activity.shape == (24, 29)
    assert activity.index[0] == 21
    assert activity.sum().sum() == traps["Counts"].sum()


def test_q7_keeps_a_night_in_one_column(traps):
    figure = next(iter(QUESTIONS["Q7"].answer(traps).figures.values()))
    heat = figure.data[0]
    column = list(heat.x).index("2023-06-08")
    for row, time, label in [
        (0, "2023-06-08 21:00", "8 June, from 21:00"),
        (5, "2023-06-09 02:00", "9 June, from 02:00"),
    ]:
        assert heat.z[row][column] == traps[traps["Timestamp"] == time]["Counts"].sum()
        assert heat.text[row][column] == label
    assert figure.layout.yaxis.ticktext[:3] == ("21:00", "00:00", "03:00")


def test_cq2_weights_add_up_to_the_greek_catch(traps):
    totals = QUESTIONS["CQ2"].answer(traps).tables["Total catch per trap"]
    assert totals["Insects"].sum() == traps.loc[traps["Name"] != 400, "Counts"].sum()


def test_cq4_judges_each_hour_separately(traps):
    data = set_count(traps, 213, "2023-06-10 23:00", 90)
    events = QUESTIONS["CQ4"].answer(data).tables["Outlier events"].set_index("When")
    assert events.loc["2023-06-10 23:00", "Insects"] == 90
    # The same count in daytime is outside the hours that the question asks about.
    data = set_count(traps, 213, "2023-06-10 12:00", 90)
    events = QUESTIONS["CQ4"].answer(data).tables["Outlier events"]
    assert "2023-06-10 12:00" not in events["When"].tolist()


def test_cq5_spectrum_peaks_at_one_day():
    hours = pd.date_range("2023-06-01", periods=20 * 24, freq="h")
    counts = pd.Series(1 + np.cos(2 * np.pi * np.arange(len(hours)) / 24), index=hours)
    assert cq5.spectrum(counts).iloc[1:].idxmax() == pytest.approx(1 / 24)


def test_cq7_finds_the_delay_between_traps(traps):
    data = traps.copy()
    data.loc[data["Name"] == 300, "Counts"] = (
        data.loc[data["Name"] == 213, "Counts"].shift(3, fill_value=0).to_numpy()
    )
    assert cq7.closest_traps(traps, cq7.LARISSA, 3)["Name"].tolist() == [217, 213, 300]
    assert "3 h (213 and 300)" in QUESTIONS["CQ7"].answer(data).notes[0]


def test_cq5_reports_first_catch_before_the_traps_overlap(traps):
    late = traps[(traps["Name"] != 217) | (traps["Timestamp"] >= "2023-06-15")]
    notes = " ".join(QUESTIONS["CQ5"].answer(late).notes)
    assert "Trap 213 caught its first insect on 1 June and trap 217 on 15 June" in notes


def test_cq5_finds_the_daily_rhythm_across_gaps():
    hours = pd.date_range("2023-06-01", periods=40 * 24, freq="h")
    counts = pd.Series(10.0 * (hours.hour < 4), index=hours)
    counts = counts[(hours.day % 5 != 0) | (hours.hour < 7)]
    assert 1 / cq5.spectrum(counts).iloc[1:].idxmax() == pytest.approx(24, abs=0.5)


def test_cq7_does_not_count_missing_hours_as_zero(traps):
    late = traps[(traps["Name"] != 217) | (traps["Timestamp"] >= "2023-06-15")]
    counts = cq7.hourly_counts(late, [213, 217])
    assert counts[217].isna().sum() == 14 * 24


def test_traps_that_caught_nothing_are_reported(traps):
    answer = QUESTIONS["CQ7"].answer(traps)
    assert "213 and 217: r =" in answer.text
    assert answer.notes[-1].endswith("300.")
    with pytest.raises(CannotAnswer, match="Trap 300 caught nothing"):
        QUESTIONS["CQ5"].answer(traps, trap_b=300)


def test_cq8_compares_the_same_hours(traps):
    hot, mild = traps.assign(Counts=1), traps.assign(Counts=traps["Timestamp"].dt.hour)
    hot = hot[hot["Timestamp"].dt.hour.isin([22, 23])]
    assert cq8.same_hours(hot, mild) == (1, 22.5)


def test_cq8_leaves_out_everything_outside_the_night(traps):
    hour = traps["Timestamp"].dt.hour
    night = (hour >= 21) | (hour < 5)
    before, after = (
        QUESTIONS["CQ8"].answer(data)
        for data in (traps, traps.assign(Counts=traps["Counts"].where(night, 1000)))
    )
    for name, table in before.tables.items():
        assert table["Readings"].sum() == night.sum()
        pd.testing.assert_frame_equal(table, after.tables[name])
    assert before.text == after.text
    assert all(len(figure.data) == 1 for figure in before.figures.values())


@pytest.mark.parametrize(
    ("question", "absent", "reason"),
    [("CQ2", {213, 217, 300, 301, 302}, "Greece"),
     ("CQ10", {213, 217, 300, 301, 302}, "Greece"), ("CQ3", {400}, "Italy"),
     ("Q2", {217}, "within 1 km")],
)  # fmt: skip
def test_says_when_the_data_cannot_answer(question, absent, reason, traps):
    with pytest.raises(CannotAnswer, match=reason):
        QUESTIONS[question].answer(traps[~traps["Name"].isin(absent)])
