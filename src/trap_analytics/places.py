"""The village or town nearest to a trap and its time zone, found without the internet.

places.csv.gz holds the places with about 500 inhabitants or more from GeoNames (cities500 of
24 December 2026, https://www.geonames.org, CC BY 4.0), without parts of towns and abandoned
places. Regions are prefectures in Greece, provinces in Italy and Spain, and the first-level
division elsewhere. The Greek names were changed to their usual English form.
"""

from functools import cache
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.spatial import cKDTree

EARTH_RADIUS = 6371
NOTE = (
    "The nearest place is the closest village or town with about 500 inhabitants or more, in a "
    "straight line. Place names: GeoNames, CC BY 4.0."
)


def _on_sphere(places: pd.DataFrame) -> np.ndarray:
    lat, long = (
        np.radians(places["Lat"].to_numpy(float)),
        np.radians(places["Long"].to_numpy(float)),
    )
    return np.column_stack([np.cos(lat) * np.cos(long), np.cos(lat) * np.sin(long), np.sin(lat)])


@cache
def _places() -> tuple[pd.DataFrame, cKDTree]:
    places = pd.read_csv(Path(__file__).parent / "places.csv.gz", keep_default_na=False)
    return places, cKDTree(_on_sphere(places))


def nearest_places(locations: pd.DataFrame) -> pd.DataFrame:
    """The place nearest to each row with a Lat and Long.

    The columns are Place, Area (region and country), Country, Zone (time zone) and Distance (km).
    """
    places, tree = _places()
    chord, row = tree.query(_on_sphere(locations))
    nearest = places.iloc[row].set_index(locations.index)
    # A town often has the same name as its region.
    region = nearest["Region"].where(nearest["Region"] != nearest["Place"], "")
    return pd.DataFrame(
        {
            "Place": nearest["Place"],
            "Area": (region + ", " + nearest["Country"]).str.strip(", "),
            "Country": nearest["Country"],
            "Zone": nearest["Zone"],
            "Distance": 2 * EARTH_RADIUS * np.arcsin(chord / 2),
        }
    )


def kilometres(distance: float) -> str:
    return f"{distance:.0f} km" if distance >= 1 else "under 1 km"


def place_labels(locations: pd.DataFrame) -> list[str]:
    """Such as "Farkadona, Trikala, Greece (3 km)" for each row with a Lat and Long."""
    return [
        f"{place}, {area} ({kilometres(distance)})"
        for place, area, distance in nearest_places(locations)[
            ["Place", "Area", "Distance"]
        ].itertuples(index=False)
    ]
