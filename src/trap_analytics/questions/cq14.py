import numpy as np
import pandas as pd
from matplotlib.colors import ListedColormap

from ..answer import Answer, CannotAnswer
from ..charts import chart, color_bar, dates, from_zero
from ..data import GREECE, day_and_month, nightly_catch, one_hour_note, trap_locations
from ..interactive import (
    CITIES,
    add_cities,
    base_map,
    button_row,
    mercator,
    plotly_scale,
    view_buttons,
)
from ..plotting import MUTED, ORANGE, ORANGES
from .cq10 import region_of

LEVELS = (5, 7, 10, 20)
# Without the palest shades, which look like the white of the traps that were never on alert.
EARLY_TO_LATE = ListedColormap(ORANGES(np.linspace(1, 0.22, 256)))


def on_alert(nights: pd.DataFrame, level: float, in_a_row: int = 2) -> pd.DataFrame:
    """1 on nights that complete a run of `in_a_row` nights at the level or above, else 0.

    Empty where one of those nights has no reading.
    """
    lowest = nights.rolling(in_a_row, min_periods=in_a_row).min()
    return (lowest >= level).astype(float).where(lowest.notna())


def first_alerts(alert: pd.DataFrame) -> pd.DataFrame:
    """For each trap that was ever on alert: the first night, the number of alerts and nights."""
    active = alert == 1
    starts = active & ~active.shift(fill_value=False)
    summary = pd.DataFrame(
        {
            "First alert": active.idxmax(),
            "Separate alerts": starts.sum(),
            "Nights on alert": active.sum(),
        }
    )
    # The first night that could complete a run; an alert there may really have begun earlier.
    summary["From the start"] = summary["First alert"] == alert.apply(pd.Series.first_valid_index)
    return summary[active.any()].rename_axis("Trap")


def views_of(places: pd.DataFrame) -> dict:
    """Latitudes and longitudes that show Greece, its region with most traps, and all traps."""

    def around(shown: pd.DataFrame, margin: float) -> tuple:
        return tuple(
            (shown[column].min() - margin, shown[column].max() + margin)
            for column in ("Lat", "Long")
        )

    views = {}
    if len(GREECE.select(places)) > len(places) / 2:
        views["Greece"] = (34.7, 41.9), (19.3, 28.5)
    region = region_of(places)
    traps = region.value_counts()
    if len(traps) and traps.iloc[0] >= 20:
        views[traps.index[0]] = around(places[region == traps.index[0]], 0.1)
    return views | {"All traps": around(places, 1)}


def alert_map(places: pd.DataFrame, alerts: dict, chosen: float, days: pd.DatetimeIndex):
    """The traps coloured by the date of their first alert, with a button for each level."""
    views = views_of(places)
    lat, long = next(iter(views.values()))
    figure = base_map(lat, long)
    add_cities(figure, CITIES)

    ticks = [day for day, date in enumerate(days) if date.day in (1, 15)]
    for level, summary in alerts.items():
        first = (summary["First alert"].reindex(places.index) - days[0]).dt.days
        for passed in (False, True):
            shown = places[first.notna() == passed]
            marker = {"size": 5, "color": "#ffffff", "line": {"color": MUTED, "width": 1}}
            text = [f"<b>Never on alert</b><br>Trap {trap}" for trap in shown.index]
            if passed:
                marker = {
                    "size": 7, "color": first[shown.index], "cmin": 0, "cmax": len(days) - 1,
                    "colorscale": plotly_scale(EARLY_TO_LATE),
                    "line": {"color": "#ffffff", "width": 0.7}, "showscale": True,
                    "colorbar": color_bar(
                        "First alert", tickvals=ticks,
                        ticktext=[f"{days[day].day} {days[day]:%b}" for day in ticks],
                    ),
                }  # fmt: skip
                text = [
                    f"<b>First alert {day_and_month(row['First alert'])}</b>"
                    f"{', when its readings began' if row['From the start'] else ''}"
                    f"<br>Trap {trap}, {row['Nights on alert']} nights on alert"
                    for trap, row in summary.loc[shown.index].iterrows()
                ]
            figure.add_scatter(
                x=shown["Long"], y=mercator(shown["Lat"]), mode="markers", marker=marker,
                text=text, hoverinfo="text", visible=level == chosen, zorder=3,
            )  # fmt: skip
    levels = button_row(
        1,
        active=list(alerts).index(chosen),
        buttons=[
            {"label": f"{level:g} moths", "method": "restyle",
             "args": [{"visible": [True, True, *(
                 other == level for other in alerts for _ in range(2))]}]}
            for level in alerts
        ],
    )  # fmt: skip
    figure.update_layout(updatemenus=[levels, view_buttons(views)], margin={"t": 96})
    return figure


def answer(data: pd.DataFrame, level: float = 7, in_a_row: int = 2, min_nights: int = 14) -> Answer:
    nights = nightly_catch(data)
    nights = nights.loc[:, nights.count() >= min_nights]
    if nights.empty:
        raise CannotAnswer(f"No trap has {min_nights} complete nights of readings.")
    alerts = {
        value: first_alerts(on_alert(nights, value, in_a_row)) for value in sorted({level, *LEVELS})
    }
    summary = alerts[level]
    if summary.empty:
        raise CannotAnswer(f"No trap caught {level:g} moths on {in_a_row} nights in a row.")

    places = trap_locations(data).drop_duplicates("Name").set_index("Name").loc[nights.columns]
    alert = on_alert(nights, level, in_a_row)
    share = alert.mean(axis=1).where(alert.count(axis=1) >= min(10, nights.shape[1]))
    figure = dates(chart("Traps on alert (%)", 260))
    figure.add_scatter(
        x=share.index, y=100 * share, mode="lines", line={"color": ORANGE, "width": 2},
        showlegend=False, name="",
        customdata=pd.DataFrame({"on": alert.sum(axis=1), "of": alert.count(axis=1)}),
        hovertemplate="<b>%{y:.0f}%</b><br>%{customdata[0]:.0f} of %{customdata[1]} traps"
        "<extra></extra>",
    )  # fmt: skip
    from_zero(figure, 100 * share.max())

    early = int(summary["From the start"].sum())
    later = summary.loc[~summary["From the start"], "First alert"]
    timing = ""
    if early:
        timing += (
            f" {early} of them did so as soon as their readings began, so their real date may be "
            "earlier."
        )
    if len(later):
        half = day_and_month(later.quantile(interpolation="lower"))
        timing += f" Half of the {'others' if early else 'traps'} first did so by {half}."
    notes = [
        f"A trap goes on alert on the {_ordinal(in_a_row)} night in a row with at least {level:g} "
        "moths. An alert is a reason to look for eggs and young larvae in the field, not to spray "
        "at once.",
    ]
    if level == 7:
        notes.append(
            "The level of 7 moths per trap and night was used in a pest management trial in "
            "cotton (Reddy and Manjunatha, 2000). It has not been confirmed for Greece, so the "
            "buttons on the map show other levels too."
        )
    notes += one_hour_note(data)
    return Answer(
        f"{len(summary)} of {nights.shape[1]} traps caught at least {level:g} moths on "
        f"{in_a_row} nights in a row.{timing} The share of traps on alert was highest on "
        f"{day_and_month(share.idxmax())}, at {share.max():.0%}.",
        notes,
        tables={
            "First alert per trap": summary.join(places)
            .sort_values("First alert")
            .assign(
                **{
                    "First alert": lambda table: table["First alert"].dt.strftime("%Y-%m-%d"),
                    "From the start": lambda table: table["From the start"].map(
                        {True: "yes", False: ""}
                    ),
                }
            )
            .reset_index(),
            "Other action levels": pd.DataFrame(
                [
                    {
                        "Moths per night": value,
                        "Traps that passed it": len(table),
                        "Share of traps (%)": 100 * len(table) / nights.shape[1],
                        "Median nights on alert": table["Nights on alert"].median(),
                    }
                    for value, table in alerts.items()
                ]
            ),
        },
        figures={
            "First alert of each trap: the darker, the earlier; white means never. Choose the "
            "action level per night": alert_map(places, alerts, level, nights.index),
            "Share of the running traps that were on alert each night": figure,
        },
    )


def _ordinal(number: int) -> str:
    return {1: "first", 2: "second", 3: "third"}.get(number, f"{number}th")
