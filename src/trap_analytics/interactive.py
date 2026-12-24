"""Maps that need no internet connection, animated 3D bar charts, and the output of figures.

The borders come from Natural Earth (public domain): countries through world-atlas 2.0.2, and the
regions of Greece from ne_10m_admin_1_states_provinces.
"""

import json
from functools import cache
from pathlib import Path

import numpy as np
import pandas as pd
import plotly.graph_objects as go
from matplotlib.colors import to_hex

from .charts import TEMPLATE, color_bar
from .plotting import FONT, GRID, HEIGHTS, INK, MUTED

FOLDER = Path(__file__).parent
SEA, LAND, BORDER = "#dbe7f0", "#fbfaf6", "#b3bac2"

CITIES = {
    "Lisbon": (38.72, -9.14), "Madrid": (40.42, -3.70), "Milan": (45.46, 9.19),
    "Rome": (41.90, 12.50), "Sofia": (42.70, 23.32), "Bucharest": (44.43, 26.10),
    "Istanbul": (41.01, 28.98), "Athens": (37.98, 23.73), "Thessaloniki": (40.64, 22.94),
}  # fmt: skip
GREEK_CITIES = {
    "Athens": (37.98, 23.73), "Thessaloniki": (40.64, 22.94), "Larissa": (39.64, 22.42),
    "Volos": (39.36, 22.94), "Lamia": (38.90, 22.43), "Ioannina": (39.66, 20.85),
    "Patras": (38.25, 21.73), "Kavala": (40.94, 24.41), "Heraklion": (35.34, 25.14),
    "Alexandroupoli": (40.85, 25.87), "Kalamata": (37.04, 22.11),
}  # fmt: skip


def plotly_scale(cmap) -> list:
    """A matplotlib colormap in the form that Plotly expects."""
    return [[i / 10, to_hex(cmap(i / 10))] for i in range(11)]


# ---- Maps ----


@cache
def borders() -> dict:
    return json.loads((FOLDER / "borders.json").read_text(encoding="utf-8"))


def mercator(lat):
    """Height of a latitude on a Mercator map, in the same unit as the longitude."""
    return np.degrees(np.log(np.tan(np.pi / 4 + np.radians(np.asarray(lat, float)) / 2)))


def outline(rings) -> dict:
    """The x and y of a filled trace that draws all rings, with a gap after each."""
    points = np.concatenate([np.vstack([ring, [np.nan, np.nan]]) for ring in rings])
    return {
        "x": points[:, 0].astype("float32"),
        "y": mercator(points[:, 1]).astype("float32"),
        "mode": "lines",
        "fill": "toself",
    }


def base_map(lat: tuple, long: tuple, limits=None) -> go.Figure:
    """Land and borders, showing the given range of latitudes and longitudes.

    `limits` is the (west, south, east, north) box beyond which the map cannot be moved.
    """
    rings = [np.array(ring) for ring in borders()["land"]]
    if limits:
        west, south, east, north = limits
        rings = [
            ring for ring in rings
            if ring[:, 0].max() > west and ring[:, 0].min() < east
            and ring[:, 1].max() > south and ring[:, 1].min() < north
        ]  # fmt: skip
    else:
        west, south, east, north = -180, -58, 180, 80
    figure = go.Figure(
        go.Scatter(
            **outline(rings), fillcolor=LAND, line={"color": BORDER, "width": 0.8}, hoverinfo="skip"
        )
    )
    bottom, top = mercator([south, north])
    figure.update_xaxes(visible=False, range=list(long), minallowed=west, maxallowed=east)
    figure.update_yaxes(
        visible=False, range=mercator(lat).tolist(), scaleanchor="x",
        minallowed=float(bottom), maxallowed=float(top),
    )  # fmt: skip
    figure.update_layout(
        template=TEMPLATE, plot_bgcolor=SEA, dragmode="pan", showlegend=False,
        hovermode="closest", margin={"l": 0, "r": 0, "t": 40, "b": 0}, meta={"kind": "map"},
    )  # fmt: skip
    return figure


# Where a name goes if the traps around the city would hide it above the dot.
CITY_NAMES = {
    "Volos": "middle right", "Lamia": "bottom left", "Thessaloniki": "middle right",
    "Patras": "middle left", "Kavala": "bottom right",
}  # fmt: skip
HALO = ", ".join(f"{x}px {y}px 1px #fff" for x in (-1, 0, 1) for y in (-1, 0, 1))


def add_cities(figure: go.Figure, cities: dict) -> None:
    places = np.array(list(cities.values()))
    figure.add_scatter(
        x=places[:, 1], y=mercator(places[:, 0]), text=list(cities), mode="markers+text",
        textposition=[CITY_NAMES.get(city, "top center") for city in cities],
        marker={"color": MUTED, "size": 4, "symbol": "square"},
        textfont={"color": INK, "size": 12, "shadow": HALO}, hoverinfo="skip", zorder=2,
    )  # fmt: skip


def button_row(row: int, **options) -> dict:
    """Buttons above a map, where they hide nothing; row 0 is the one next to the map.

    The top margin of the figure needs 48 pixels per row.
    """
    return {
        "type": "buttons", "direction": "right", "x": 0, "xanchor": "left", "y": 1,
        "yanchor": "bottom", "pad": {"b": 6 + 44 * row}, "bgcolor": "#ffffff",
    } | options  # fmt: skip


def view_buttons(views: dict) -> dict:
    """Buttons that move the map; each view has a range of latitudes and one of longitudes."""
    return button_row(
        0,
        showactive=False,
        buttons=[
            {"label": label, "method": "relayout",
             "args": [{"xaxis.range": list(long), "yaxis.range": mercator(lat).tolist()}]}
            for label, (lat, long) in views.items()
        ],
    )  # fmt: skip


# ---- 3D bars ----

HALF = 0.42
# Most bars are low and a few are very high. With the cube root of the height, the colours spread
# over all of them instead of leaving the low ones alike.
COLOR_POWER = 1 / 3
CORNERS = np.array(
    [[-1, -1, 0], [1, -1, 0], [1, 1, 0], [-1, 1, 0], [-1, -1, 1], [1, -1, 1], [1, 1, 1], [-1, 1, 1]]
) * [HALF, HALF, 1]
# Two triangles for the top and for each of the four sides; nobody sees the bottom.
FACES = np.array(
    [[4, 5, 6], [4, 6, 7], [0, 1, 5], [0, 5, 4], [1, 2, 6], [1, 6, 5],
     [2, 3, 7], [2, 7, 6], [3, 0, 4], [3, 4, 7]]
)  # fmt: skip


def color_ticks(highest: float) -> dict:
    """Round numbers of insects for the colour bar, not too close to each other."""
    ticks = [0]
    for value in [1, 2, 5, 10, 20, 50, 100, 200, 500, 1000, 2000, 5000, 10000, 20000, 50000]:
        gap = (value**COLOR_POWER - ticks[-1] ** COLOR_POWER) / highest**COLOR_POWER
        if value <= highest and gap > 0.09:
            ticks.append(value)
    return {
        "tickvals": [tick**COLOR_POWER for tick in ticks],
        "ticktext": [f"{tick:,}" for tick in ticks],
    }


def height_ticks(highest: float) -> list[float]:
    """Round heights for the vertical axis; zero is the floor, where its label would only collide
    with those of the other axes."""
    rough = highest / 5
    unit = 10 ** np.floor(np.log10(rough))
    step = max(unit * next(size for size in (1, 2, 5, 10) if size * unit >= rough), 1)
    return np.arange(step, highest, step).tolist()


def bar_chart(x, y, height, labels, hover: str, scene: dict, camera: tuple) -> go.Figure:
    """Bars standing on whole numbers x and y, each in one colour that follows its height.

    `labels` holds one row of values per bar for `hover`, a Plotly hover template. `camera` is
    MATLAB's view(azimuth, elevation) in degrees.
    """
    height = np.asarray(height, float)
    base = np.column_stack([x, y, np.zeros(len(height))])
    size = np.column_stack([np.ones(len(height)), np.ones(len(height)), height])
    points = (base[:, None] + CORNERS[None] * size[:, None]).reshape(-1, 3)
    i, j, k = (FACES[None] + 8 * np.arange(len(height))[:, None, None]).reshape(-1, 3).T
    azimuth, elevation = np.radians(camera)
    distance = scene.get("distance", 1.95)
    figure = go.Figure(
        go.Mesh3d(
            x=points[:, 0].astype("float32"),
            y=points[:, 1].astype("float32"),
            z=points[:, 2].astype("float32"),
            i=i.tolist(), j=j.tolist(), k=k.tolist(),
            intensity=np.repeat(np.power(height, COLOR_POWER), 8).astype("float32"),
            cmin=0, cmax=float(height.max() ** COLOR_POWER), colorscale=plotly_scale(HEIGHTS),
            colorbar=color_bar("Insects", len=0.75) | color_ticks(height.max()),
            customdata=np.repeat(np.asarray(labels, float), 8, axis=0),
            hovertemplate=hover + "<extra></extra>",
            flatshading=True,
            lighting={"ambient": 0.72, "diffuse": 0.55, "specular": 0.03, "fresnel": 0},
            lightposition={"x": 2000, "y": -3000, "z": 6000},
        )
    )  # fmt: skip
    axis = {
        "gridcolor": GRID, "zerolinecolor": GRID, "tickfont": {"color": MUTED, "size": 12},
        "tickangle": 0,
    }  # fmt: skip
    figure.update_layout(
        template=TEMPLATE,
        margin={"l": 0, "r": 0, "t": 40, "b": 0},
        scene={
            "xaxis": axis | scene["xaxis"],
            "yaxis": axis | scene["yaxis"],
            "zaxis": axis
            | {
                "title": {"text": "Insects"},
                "range": [0, float(height.max())],
                "tickvals": height_ticks(height.max()),
                "tickformat": ",",
            },
            "aspectmode": "manual",
            "aspectratio": scene["aspectratio"],
            "camera": {
                "eye": {
                    "x": distance * np.cos(elevation) * np.sin(azimuth),
                    "y": -distance * np.cos(elevation) * np.cos(azimuth),
                    "z": distance * np.sin(elevation),
                },
                "center": {"x": 0, "y": 0, "z": -0.25},
            },
        },
    )
    return figure.update_scenes({f"{name}axis_title_font_size": 13 for name in "xyz"})


def from_above(figure: go.Figure, x, y, height, hover: str, rows=None) -> go.Figure:
    """The bars of `bar_chart` as a heatmap in the same colours, with gaps where there is no bar.

    `rows` holds a name for each y from 0 on, which `hover` can show as %{text}.
    """
    grid = pd.DataFrame({"x": x, "y": y, "height": height}).pivot(
        index="y", columns="x", values="height"
    )
    lowest = 0 if rows else grid.index.min()
    highest = len(rows) - 1 if rows else grid.index.max()
    grid = grid.reindex(
        index=range(lowest, highest + 1), columns=range(grid.columns.min(), grid.columns.max() + 1)
    )
    return figure.add_heatmap(
        x=grid.columns, y=grid.index, z=grid**COLOR_POWER, customdata=grid,
        text=[[name] * grid.shape[1] for name in rows] if rows else None, texttemplate="",
        zmin=0, zmax=float(grid.max().max() ** COLOR_POWER), colorscale=plotly_scale(HEIGHTS),
        colorbar=color_bar("Insects") | color_ticks(grid.max().max()),
        hovertemplate=hover, hoverongaps=False,
    ).update_layout(hovermode="closest", yaxis_showgrid=False)  # fmt: skip


def rotating(figure: go.Figure) -> go.Figure:
    """Turn the chart round its vertical axis, at MATLAB's half a degree per 1/30 second."""
    return figure.update_layout(meta={"animation": "rotate", "degreesPerSecond": 15})


def step_by_step(figure: go.Figure, bars_shown, labels) -> go.Figure:
    """Build the chart up: step n shows the first `bars_shown[n]` bars and `labels[n]`."""
    figure.add_annotation(
        text=labels[-1], x=0.98, y=0.97, xref="paper", yref="paper", showarrow=False,
        xanchor="right", font={"size": 16, "color": INK},
    )  # fmt: skip
    triangles = [int(count) * len(FACES) for count in bars_shown]
    return figure.update_layout(
        meta={
            "animation": "steps", "stepsPerSecond": 2.5, "triangles": triangles,
            "labels": list(labels),
        }
    )  # fmt: skip


# ---- Output ----


def script() -> str:
    """JavaScript that draws a figure and plays its animation."""
    return (FOLDER / "interactive.js").read_text(encoding="utf-8")


def save(figures: dict[str, go.Figure], path) -> None:
    """Write figures with their captions to one HTML file that works without internet."""
    from plotly.offline import get_plotlyjs

    shown = [{"caption": caption, "figure": json.loads(figure.to_json())}
             for caption, figure in figures.items()]  # fmt: skip
    data = json.dumps(shown).replace("</", "<\\/")
    Path(path).write_text(
        '<!doctype html><html lang="en"><meta charset="utf-8">'
        '<meta name="viewport" content="width=device-width, initial-scale=1">'
        f"<title>{Path(path).stem}</title>"
        "<style>body{margin:24px auto;padding:0 16px;max-width:1080px;color:#191919;font:16px "
        + FONT
        + "}h2{margin:32px 0 4px;font-size:17px}.hint{margin:0 0 12px;font-size:13px;color:#666}"
        ".about{margin:0 0 6px;max-width:72ch;font-size:14px}"
        ".chart{height:600px}.controls{display:flex;gap:16px}.controls input{flex:1}</style>"
        f"<body><script>{get_plotlyjs()}</script><script>{script()}\n"
        f"for (const {{ caption, figure }} of {data}) {{\n"
        "  const title = document.createElement('h2');\n"
        "  const hint = document.createElement('p');\n"
        "  const about = document.createElement('p');\n"
        "  const chart = document.createElement('div');\n"
        "  title.textContent = caption;\n"
        "  Object.assign(about, { className: 'about', textContent: figure.layout.meta?.about });\n"
        "  Object.assign(hint, { className: 'hint', textContent: hintFor(figure) });\n"
        "  chart.className = 'chart';\n"
        "  document.body.append(title, ...(about.textContent ? [about] : []), hint, chart);\n"
        "  drawFigure(chart, figure);\n"
        "}</script></body></html>",
        encoding="utf-8",
    )


def weighted_quantiles(values: pd.Series, weights: pd.Series, shares) -> list:
    """The values below which the given shares of the total weight lie."""
    order = values.sort_values().index
    running = weights[order].cumsum() / weights.sum()
    return [values[order].iloc[int(np.searchsorted(running, share))] for share in shares]
