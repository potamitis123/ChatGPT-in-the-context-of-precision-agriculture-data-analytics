import pandas as pd

from ..answer import Answer
from ..data import trap_locations
from ..interactive import CITIES, add_cities, base_map, button_row, mercator
from ..places import NOTE, kilometres, nearest_places, place_labels
from ..plotting import BLUE


def answer(data: pd.DataFrame) -> Answer:
    traps = trap_locations(data)
    places = traps.groupby(["Lat", "Long"], sort=False)["Name"].agg(list).reset_index()

    nearest = nearest_places(places)
    places["Near"] = nearest["Distance"].map(kilometres) + " from " + nearest["Place"]
    places["Area"] = nearest["Area"]

    lat = (places["Lat"].min() - 1, places["Lat"].max() + 1)
    long = (places["Long"].min() - 1, places["Long"].max() + 1)
    world = base_map(lat, long)
    add_cities(world, CITIES)
    world.add_scatter(
        x=places["Long"], y=mercator(places["Lat"]), mode="markers",
        marker={"color": BLUE, "size": 6, "line": {"color": "#ffffff", "width": 0.7}},
        text=[f"Trap {', '.join(map(str, names))}" for names in places["Name"]],
        customdata=places[["Lat", "Long", "Near", "Area"]],
        hovertemplate="<b>%{text}</b><br>%{customdata[2]}<br>%{customdata[3]}<br>"
        "%{customdata[0]:.4f}, %{customdata[1]:.4f}<extra></extra>",
    )  # fmt: skip
    views = {"All traps": (long, mercator(lat).tolist()), "World": ((-180, 180), (-65, 130))}
    buttons = button_row(
        0,
        showactive=False,
        buttons=[
            {"label": label, "method": "update",
             "args": [
                 # City names (the middle trace) would pile up on the world map.
                 {"visible": [True, label != "World", True]},
                 {"xaxis.range": list(x), "yaxis.range": list(y)},
             ]}
            for label, (x, y) in views.items()
        ],
    )  # fmt: skip
    world.update_layout(updatemenus=[buttons], margin={"t": 52})

    return Answer(
        f"There are {len(places)} unique locations for {traps['Name'].nunique()} traps.",
        [NOTE],
        tables={
            "Trap locations": traps.rename(columns={"Name": "Trap"}).assign(
                **{"Nearest place": place_labels(traps)}
            )
        },
        figures={"Every trap location": world},
    )
