from calendar import month_name

import numpy as np
import pandas as pd

from ..answer import Answer, CannotAnswer
from ..charts import chart
from ..data import distances_km, nightly_catch, one_hour_note, trap_locations
from ..interactive import CITIES, GREEK_CITIES, add_cities, base_map, mercator, view_buttons
from ..plotting import AQUA, BLUE, GRID, ORANGE
from .cq2 import LIMITS
from .cq14 import views_of


def season_average(data: pd.DataFrame, months: tuple, min_nights: int = 20) -> pd.DataFrame:
    """Location of each trap and its average catch per night in the given months."""
    nights = nightly_catch(data)
    nights = nights[nights.index.month.isin(months)]
    average = nights.mean()[nights.count() >= min_nights].rename("Catch")
    return trap_locations(data).drop_duplicates("Name").set_index("Name").join(average, how="inner")


def with_nearby(traps: pd.DataFrame, others: pd.DataFrame, max_km: float) -> pd.DataFrame:
    """Add the average catch of the `others` within `max_km`, and keep the traps that have any."""
    near = distances_km(traps, others) <= max_km
    if traps is others:
        np.fill_diagonal(near, False)
    # The average of logarithms, so that one very busy trap does not decide for all.
    total = near @ np.log1p(others["Catch"].to_numpy())
    with np.errstate(invalid="ignore"):
        nearby = np.expm1(total / near.sum(axis=1))
    return traps.assign(Nearby=nearby)[near.any(axis=1)]


def rank_correlation(pairs: pd.DataFrame) -> float:
    return pairs["Catch"].corr(pairs["Nearby"], method="spearman")


def answer(
    data: pd.DataFrame,
    other: pd.DataFrame | None = None,
    max_km: float = 5,
    months: tuple = (7, 8),
) -> Answer:
    if other is None:
        raise CannotAnswer("This question compares two seasons, and only one was given.")
    seasons = sorted([data, other], key=lambda season: season["Timestamp"].min())
    before, after = (season["Timestamp"].dt.year.mode()[0] for season in seasons)
    if before == after:
        raise CannotAnswer("Both datasets cover the same season.")
    first, second = (season_average(season, months) for season in seasons)
    pairs = with_nearby(first, second, max_km)
    if len(pairs) < 10:
        raise CannotAnswer(
            f"Fewer than 10 traps have one from the other season within {max_km} km."
        )

    between = rank_correlation(pairs)
    within = [rank_correlation(with_nearby(season, season, max_km)) for season in (first, second)]
    hot_before = pairs["Catch"].rank(pct=True) > 2 / 3
    hot_after = pairs["Nearby"].rank(pct=True) > 2 / 3
    again = hot_after[hot_before].mean()
    groups = {
        f"High in {before} and {after}": (hot_before & hot_after, ORANGE, "diamond", 10),
        f"High in {before} only": (hot_before & ~hot_after, BLUE, "circle", 8),
        f"High in {after} only": (~hot_before & hot_after, AQUA, "square", 8),
        "High in neither": (~hot_before & ~hot_after, "#9aa1a9", "circle", 5),
    }

    views = views_of(pairs)
    if "Greece" in views:
        places = base_map(*views["Greece"], LIMITS)
        add_cities(places, GREEK_CITIES)
        views.pop("All traps")
    else:
        places = base_map(*views["All traps"])
        add_cities(places, CITIES)
    places.data[0].showlegend = places.data[1].showlegend = False
    # The places that stayed high come last, so that nothing hides them.
    for name, (chosen, color, symbol, size) in reversed(groups.items()):
        shown = pairs[chosen]
        places.add_scatter(
            x=shown["Long"], y=mercator(shown["Lat"]), mode="markers", name=name, zorder=3,
            marker={"color": color, "symbol": symbol, "size": size,
                    "line": {"color": "#ffffff", "width": 0.7}},
            text=[
                f"<b>Trap {trap} of {before}</b><br>{before}: {row['Catch']:.1f} moths per night"
                f"<br>{after}, nearby: {row['Nearby']:.1f} moths per night"
                for trap, row in shown.iterrows()
            ],
            hoverinfo="text",
        )  # fmt: skip
    places.update_layout(
        showlegend=True, margin={"t": 52, "b": 60},
        updatemenus=[view_buttons(views)] if views else [],
        legend={
            "orientation": "h", "x": 0, "y": -0.01, "yanchor": "top", "traceorder": "reversed",
        },
    )  # fmt: skip

    figure = chart(f"{after}: moths per night in traps within {max_km:g} km", 380, legend=True)
    for name, (chosen, color, symbol, size) in groups.items():
        shown = pairs[chosen]
        # A logarithmic axis has no zero, so everything moves up by 0.1.
        figure.add_scatter(
            x=shown["Catch"] + 0.1, y=shown["Nearby"] + 0.1, mode="markers", name=name,
            marker={"color": color, "symbol": symbol, "size": size + 1,
                    "line": {"color": "#ffffff", "width": 0.7}},
            text=[
                f"<b>Trap {trap} of {before}</b><br>{before}: {row['Catch']:.1f} moths per night"
                f"<br>{after}, nearby: {row['Nearby']:.1f} moths per night"
                for trap, row in shown.iterrows()
            ],
            hoverinfo="text",
        )  # fmt: skip
    ticks = {
        "type": "log",
        "tickvals": [0.1, 1.1, 10.1, 100.1],
        "ticktext": ["0", "1", "10", "100"],
    }
    figure.update_layout(hovermode="closest")
    figure.update_xaxes(
        **ticks, title_text=f"{before}: moths per night in the trap", showgrid=True, gridcolor=GRID
    )
    figure.update_yaxes(**ticks, fixedrange=False)

    verdict = "Hardly" if between < 0.25 else "Partly" if between < 0.6 else "Largely"
    return Answer(
        f"{verdict}. {len(pairs)} traps of {before} had a trap within {max_km:g} km in {after}. "
        f"Of the third that caught the most in {before}, {again:.0%} lay in the top third again in "
        f"{after}; pure chance would give 33%.",
        [
            f"The rank correlation between the two seasons is {between:.2f} (0 is no link, 1 a "
            f"perfect one). Within one season, traps that close reach {within[0]:.2f} in {before} "
            f"and {within[1]:.2f} in {after}. So even neighbouring fields differ a lot, and a year "
            "in between weakens the link further.",
            "The traps moved between the seasons, so this compares places, not the same trap "
            "twice. It uses the average catch per night in "
            f"{' and '.join(month_name[month] for month in months)}.",
            "Crop rotation, spraying and the crop around a trap also change from year to year, and "
            "the data does not record them.",
            *(note for season in seasons for note in one_hour_note(season)),
        ],
        tables={
            "Traps compared": pairs.rename(
                columns={
                    "Catch": f"Moths per night {before}",
                    "Nearby": f"Moths per night nearby {after}",
                }
            )
            .sort_values(f"Moths per night {before}", ascending=False)
            .rename_axis("Trap")
            .reset_index()
        },
        figures={
            f"High means in the top third of the season. Places of the {before} traps": places,
            "Each trap against the traps near it in the other season": figure,
        },
    )
