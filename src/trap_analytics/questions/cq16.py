import numpy as np
import pandas as pd
from scipy.signal import find_peaks

from ..answer import Answer, CannotAnswer
from ..charts import axis, dates, dot, panels, reference
from ..data import day_and_month, nightly_catch, one_hour_note, steady_traps, trap_locations
from ..plotting import BLUE
from .cq10 import region_of

# Helicoverpa armigera, from the degree-day model of Oregon State University (Coop, 2018): warmth
# counts between these temperatures (°C), and a generation needs this many day-degrees from one
# peak flight to the next.
COLDEST, WARMEST, GENERATION = 10.56, 38, 605


def day_degrees(data: pd.DataFrame) -> pd.Series:
    """Warmth per day that counts for development, from the median temperature of the traps."""
    hourly = data.groupby("Timestamp")["Temperature"].median()
    return (hourly.clip(COLDEST, WARMEST) - COLDEST).resample("D").mean().interpolate()


def flight(nights: pd.DataFrame, min_traps: int = 5) -> pd.Series:
    """Catch relative to each trap's own average, so that no single trap dominates (5 nights)."""
    relative = nights / nights.mean()
    level = relative.mean(axis=1).where(relative.count(axis=1) >= min_traps)
    level = level.rolling(5, center=True, min_periods=3).mean()
    return level.loc[level.first_valid_index() : level.last_valid_index()].interpolate()


def peaks_of(level: pd.Series) -> pd.DatetimeIndex:
    return level.index[find_peaks(level, prominence=0.3, distance=10)[0]]


def clear_peaks(nights: pd.DataFrame, draws: int = 200, seed: int = 0) -> pd.DatetimeIndex:
    """The peaks that come back, within 3 days, in 80% of the random redraws of the traps."""
    peaks = peaks_of(flight(nights))
    random = np.random.default_rng(seed)
    found = np.zeros(len(peaks))
    for _ in range(draws):
        redrawn = peaks_of(
            flight(nights.iloc[:, random.integers(0, nights.shape[1], nights.shape[1])])
        )
        found += [(abs(redrawn - peak).days <= 3).any() for peak in peaks]
    return peaks[found >= 0.8 * draws]


def one_generation_after(peak: pd.Timestamp, warmth: pd.Series) -> pd.Timestamp:
    """The day on which a generation is complete.

    Days after the last reading count as warm as the average of the last two weeks.
    """
    total = warmth[warmth.index > peak].cumsum()
    done = total >= GENERATION
    if done.any():
        return done.idxmax()
    missing = GENERATION - (total.iloc[-1] if len(total) else 0)
    return warmth.index[-1] + pd.Timedelta(days=int(np.ceil(missing / warmth[-14:].mean())))


def answer(data: pd.DataFrame, min_traps: int = 10, tolerance: int = 5) -> Answer:
    places = trap_locations(data).drop_duplicates("Name").set_index("Name")
    region = region_of(places)
    nights = steady_traps(nightly_catch(data))
    groups = nights.columns.to_series().groupby(region.reindex(nights.columns))
    groups = {name: list(traps) for name, traps in groups if len(traps) >= min_traps}
    if not groups:
        raise CannotAnswer(f"No Greek region has {min_traps} traps with enough nights and insects.")

    rows, waves, by_chance = [], {}, []
    for name in sorted(groups, key=lambda name: -len(groups[name])):
        level = flight(nights[groups[name]])
        warmth = day_degrees(data[data["Name"].isin(groups[name])])
        peaks = clear_peaks(nights[groups[name]])
        waves[name] = level, peaks
        for number, peak in enumerate(peaks):
            due, later = one_generation_after(peak, warmth), peaks[number + 1 :]
            row = {
                "Region": name, "Traps": len(groups[name]), "Peak": peak,
                "Catch against average": level[peak], "One generation later": due,
                "Nearest later peak": pd.NaT, "Days off": np.nan,
            }  # fmt: skip
            if due <= level.index[-1]:
                # Peaks lie at least 10 days apart, so a random guess would start there.
                days = level.index[level.index >= peak + pd.Timedelta(days=10)]
                near = [(abs(later - day).days <= tolerance).any() for day in days]
                by_chance.append(np.mean(near))
                if len(later):
                    nearest = later[abs(later - due).argmin()]
                    row |= {"Nearest later peak": nearest, "Days off": (nearest - due).days}
            rows.append(row)
    table = pd.DataFrame(rows)
    if table.empty:
        raise CannotAnswer("No flight wave stands out clearly enough in any region.")

    band = "rgba(244,114,48,0.18)"
    figure = dates(
        panels([(name, f"{len(groups[name])} traps") for name in waves], 125, legend=True,
               same_y=True)
    )  # fmt: skip
    for panel, (name, (level, peaks)) in enumerate(waves.items()):
        due = table.loc[
            (table["Region"] == name) & (table["One generation later"] <= level.index[-1]),
            "One generation later",
        ]
        for day in due:
            figure.add_shape(
                type="rect", x0=day - pd.Timedelta(days=tolerance),
                x1=day + pd.Timedelta(days=tolerance), yref=f"{axis(panel)} domain", y0=0, y1=1,
                fillcolor=band, line_width=0, layer="below",
            )  # fmt: skip
        reference(figure, 1, "", panel)
        figure.add_scatter(
            x=level.index, y=level, yaxis=axis(panel), mode="lines", name=name, showlegend=False,
            line={"color": BLUE, "width": 2}, hovertemplate="<b>%{y:.1f}</b> × average",
        )  # fmt: skip
        every = peaks_of(level)
        for days, label, marker in [
            (peaks, "Clear peak", dot(BLUE, 11)),
            (every.difference(peaks), "Less certain peak",
             {"color": "#ffffff", "size": 8, "line": {"color": BLUE, "width": 1.5}}),
        ]:  # fmt: skip
            figure.add_scatter(
                x=days, y=level[days], yaxis=axis(panel), mode="markers+text", marker=marker,
                text=[f"{day.day} {day:%b}" for day in days], textposition="top center",
                textfont={"size": 12}, name=label, legendgroup=label, showlegend=panel == 0,
                hoverinfo="skip", cliponaxis=False,
            )  # fmt: skip
    # Without data, only for the legend.
    figure.add_scatter(
        x=[None], y=[None], mode="markers", name="One generation after a clear peak",
        marker={"color": band, "size": 13, "symbol": "square"},
    )  # fmt: skip
    top = max(level.max() for level, _ in waves.values()) * 1.25
    figure.update_yaxes(range=[0, top], nticks=4)

    hits = int((table["Days off"].abs() <= tolerance).sum())
    checked = len(by_chance)
    last = table.groupby("Region", sort=False).tail(1).iloc[0]
    due, end = last["One generation later"], data["Timestamp"].max()
    forecast = (
        f"By warmth alone, the generation after the last peak in {last['Region']} would be due "
        f"around {day_and_month(due)}{', or later in cooler weather' if due > end else ''}."
    )
    if checked >= 3:
        expected = np.mean(by_chance) * checked
        trusted = hits > max(2 * expected, 0.5 * checked)
        forecast += (
            f" {'That rule held so far' if trusted else 'Do not rely on that date'}: it was right, "
            f"within {tolerance} days, for {hits} of {checked} earlier peaks, and random dates "
            f"would be right for about {expected:.0f}."
        )
    else:
        forecast += " This season has too few earlier clear peaks to test that rule."
    notes = [
        f"The rule: a generation needs {GENERATION} day-degrees above {COLDEST} °C from one peak "
        "flight to the next (Oregon State University model of the cotton bollworm). The "
        "temperatures come from the traps, which can warm up in the sun.",
        "Moths also fly in from elsewhere and generations overlap, so not every wave follows from "
        "the one before. The traps themselves show a new wave more surely than the calendar does.",
        "Only peaks that come back in 80% of the random redraws of the traps count as clear. "
        f"Regions with fewer than {min_traps} suitable traps are left out.",
        *one_hour_note(data),
    ]
    listed = "; ".join(
        f"{name}: {_listing(peaks)}" for name, (_, peaks) in waves.items() if len(peaks)
    )
    return Answer(
        f"Clear peaks by region: {listed}. {forecast}",
        notes,
        tables={
            "Peaks and forecast": table.assign(
                **{
                    column: table[column].dt.strftime("%Y-%m-%d").fillna("")
                    for column in ("Peak", "One generation later", "Nearest later peak")
                }
            )
        },
        figures={
            "Flight activity per region, as a multiple of each trap's own average (dashed line), "
            "averaged over 5 nights": figure
        },
    )


def _listing(days: pd.DatetimeIndex) -> str:
    names = [day_and_month(day) for day in days]
    return " and ".join([", ".join(names[:-1]), names[-1]] if len(names) > 1 else names)
