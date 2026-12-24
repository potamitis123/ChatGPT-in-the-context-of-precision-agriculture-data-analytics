import numpy as np
import pandas as pd

from ..answer import Answer, CannotAnswer
from ..charts import color_bar
from ..data import GREECE
from ..interactive import GREEK_CITIES, add_cities, base_map, mercator, plotly_scale
from ..plotting import INK, ORANGES

KM_PER_DEGREE = 111.32
LIMITS = (12, 32, 36, 45)


def catch_nearby(totals: pd.DataFrame, reach_km: float = 30, step: float = 0.04):
    """Insects around each point of a grid; a trap counts fully at 0 km and hardly at `reach_km`.

    The weight is a Gaussian that falls to 14% at `reach_km`.
    """
    long = np.arange(totals["Long"].min() - 0.5, totals["Long"].max() + 0.5, step)
    height = mercator(totals["Lat"])
    y = np.arange(height.min() - 0.6, height.max() + 0.6, step)
    grid = np.zeros((len(y), len(long)))
    for lat, trap_long, trap_y, count in zip(
        totals["Lat"], totals["Long"], height, totals["Counts"]
    ):
        km = KM_PER_DEGREE * np.cos(np.radians(lat))
        squared = ((long - trap_long) * km) ** 2 + ((y[:, None] - trap_y) * km) ** 2
        grid += count * np.exp(-2 * squared / reach_km**2)
    return long, y, grid


def answer(data: pd.DataFrame) -> Answer:
    greek = GREECE.select(data)
    if greek.empty:
        raise CannotAnswer("No trap in this dataset is in Greece.")

    totals = greek.groupby(["Name", "Lat", "Long"])["Counts"].sum().reset_index()
    totals = totals.sort_values("Counts", ascending=False, ignore_index=True)

    greece_map = base_map((34.7, 41.9), (19.3, 28.5), LIMITS)
    long, y, nearby = catch_nearby(totals)
    colors = plotly_scale(ORANGES)[2:]
    colors = [[(at - 0.2) / 0.8, color] for at, color in colors]
    greece_map.add_heatmap(
        x=long, y=y, z=np.where(nearby < nearby.max() / 50, np.nan, nearby).astype("float32"),
        colorscale=colors, zmin=0, opacity=0.8, zsmooth="best", hoverinfo="skip", zorder=1,
        colorbar=color_bar("Insects<br>nearby"),
    )  # fmt: skip
    greece_map.add_scatter(
        x=totals["Long"], y=mercator(totals["Lat"]), mode="markers",
        marker={"color": INK, "size": 4, "opacity": 0.5},
        customdata=totals[["Name", "Counts"]],
        hovertemplate="<b>%{customdata[1]:,} insects</b><br>Trap %{customdata[0]}<extra></extra>",
        zorder=2,
    )  # fmt: skip

    add_cities(greece_map, GREEK_CITIES)

    busiest = totals.iloc[0]
    if not busiest["Counts"]:
        raise CannotAnswer("No Greek trap in this dataset caught an insect.")
    few = min(10, len(totals))
    share = totals["Counts"].head(few).sum() / totals["Counts"].sum()
    uneven = len(totals) > few and share > 2 * few / len(totals)
    return Answer(
        f"Catches are {'concentrated in a few places' if uneven else 'spread over the traps'}: "
        f"{few} of the {len(totals)} Greek traps account "
        f"for {share:.0%} of the insects. The busiest is trap {totals['Name'][0]} at "
        f"{busiest['Lat']:.3f}, {busiest['Long']:.3f}, with {busiest['Counts']:,.0f} insects.",
        tables={
            "Total catch per trap": totals.rename(columns={"Name": "Trap", "Counts": "Insects"})
        },
        figures={
            "Insects caught within about 30 km over the season; each dot is a trap": greece_map
        },
    )
