"""Interactive charts that share one look: lines, dots, bars and heatmaps.

A chart has one or more panels, one below the other, that share the horizontal axis. Each panel
has a header with what it shows, instead of a rotated axis title.
"""

import pandas as pd
import plotly.graph_objects as go

from .plotting import AQUA, AXIS, BLUE, FONT, GRID, INK, MUTED, ORANGE

HEADER = 34  # pixels above each panel for its header
LEGEND = 30  # pixels above that for the legend
BOTTOM = 36  # pixels below the panels; an axis title makes its own room

_AXIS = {
    "automargin": True, "zeroline": False, "tickfont": {"size": 12, "color": MUTED},
    "title": {"font": {"size": 13, "color": MUTED}, "standoff": 10},
}  # fmt: skip
TEMPLATE = go.layout.Template(
    layout={
        "font": {"family": FONT, "size": 13, "color": INK},
        "colorway": [BLUE, ORANGE, AQUA],
        "paper_bgcolor": "#ffffff",
        "plot_bgcolor": "#ffffff",
        "hoverlabel": {
            "bgcolor": "#ffffff", "bordercolor": AXIS, "align": "left",
            "font": {"family": FONT, "size": 13, "color": INK},
        },
        "xaxis": _AXIS | {
            "showgrid": False, "showline": True, "linecolor": AXIS, "ticks": "outside",
            "tickcolor": AXIS, "ticklen": 4, "spikecolor": "#9aa1a9", "spikethickness": 1,
            "spikedash": "solid", "spikesnap": "data",
        },
        "yaxis": _AXIS | {"gridcolor": GRID, "nticks": 6, "separatethousands": True},
        "legend": {
            "orientation": "h", "x": 0, "xanchor": "left", "yanchor": "bottom",
            "font": {"size": 13, "color": INK},
        },
        "modebar": {"bgcolor": "rgba(0,0,0,0)", "color": "#a3abb3", "activecolor": BLUE},
    }
)  # fmt: skip


def axis(panel: int) -> str:
    """Plotly's name for the vertical axis of a panel, counted from 0."""
    return "y" if panel == 0 else f"y{panel + 1}"


def panels(
    headers: list[tuple[str, str]],
    height: int,
    *,
    legend: bool = False,
    same_y: bool = False,
    zoom: bool = True,
) -> go.Figure:
    """Empty panels of `height` pixels, with a (title, unit) header above each.

    `same_y` gives all of them the same vertical scale. Charts with only a few bars or points do
    without `zoom`.
    """
    pitch = height + HEADER
    plot = len(headers) * pitch - HEADER
    top = HEADER + 14 + LEGEND * legend
    figure = go.Figure()
    figure.update_layout(
        template=TEMPLATE,
        meta={"kind": "chart" if zoom else "fixed"},
        height=plot + top + BOTTOM,
        margin={"l": 12, "r": 16, "t": top, "b": BOTTOM},
        hovermode="x unified",
        hoversubplots="axis",
        showlegend=legend,
        legend={"y": 1 + HEADER / plot},
        xaxis={"anchor": axis(len(headers) - 1), "fixedrange": not zoom},
    )
    for panel, (title, unit) in enumerate(headers):
        upper = 1 - panel * pitch / plot
        figure.update_layout(
            {
                axis(panel).replace("y", "yaxis"): {
                    "domain": [max(upper - height / plot, 0), upper],
                    "fixedrange": True,
                    "matches": "y" if same_y and panel else None,
                }
            }
        )
        text = [f"<b>{title}</b>"] * bool(title)
        text += [f'<span style="color:{MUTED}">{unit}</span>'] * bool(unit)
        figure.add_annotation(
            text="  ".join(text), x=0, xref="paper", xanchor="left", y=upper, yref="paper",
            yanchor="bottom", yshift=7, showarrow=False, font={"size": 13}, align="left",
        )  # fmt: skip
    return figure


def chart(unit: str = "", height: int = 300, **options) -> go.Figure:
    """A single panel; `unit` says what its vertical axis shows."""
    return panels([("", unit)], height, **options)


def dates(figure: go.Figure, hover: str = "%-d %B %Y") -> go.Figure:
    """Show dates on the horizontal axis, and hours once the reader has zoomed in far enough."""
    day = 24 * 3600 * 1000
    return figure.update_xaxes(
        type="date",
        hoverformat=hover,
        tickformatstops=[
            {"dtickrange": [None, day - 1], "value": "%H:%M<br>%-d %b"},
            {"dtickrange": [day, None], "value": "%-d %b"},
        ],
    )


def from_zero(figure: go.Figure, highest: float, panel: int = 0) -> None:
    """Start the vertical axis at zero, with enough room below for whole dots on that line."""
    figure.update_layout(
        {axis(panel).replace("y", "yaxis"): {"range": [-0.04 * highest, 1.08 * highest]}}
    )


def reference(figure: go.Figure, value: float, label: str, panel: int = 0) -> None:
    """A dashed line across a panel, with its name and number at the left end."""
    figure.add_shape(
        type="line", xref="paper", x0=0, x1=1, yref=axis(panel), y0=value, y1=value,
        line={"color": MUTED, "width": 1.5, "dash": "6px,4px"},
        layer="between",
        label={"text": label, "textposition": "start", "yanchor": "bottom", "padding": 3,
               "font": {"size": 12, "color": MUTED}},
    )  # fmt: skip


def heat_axes(figure: go.Figure, count: int = 1, first: int = 0) -> None:
    """The 24 hours of a day from top to bottom, for each panel. Row 0 is the hour `first`."""
    for panel in range(count):
        figure.update_layout(
            {
                axis(panel).replace("y", "yaxis"): {
                    "autorange": "reversed",
                    "showgrid": False,
                    "tickvals": list(range(0, 24, 3)),
                    "ticktext": [f"{(first + row) % 24:02}:00" for row in range(0, 24, 3)],
                }
            }
        )
    figure.update_layout(hovermode="closest")
    dates(figure)


def color_bar(title: str, **options) -> dict:
    return {
        "title": {"text": title, "font": {"size": 12, "color": MUTED}}, "thickness": 12,
        "outlinewidth": 0, "tickfont": {"size": 12, "color": MUTED}, "xpad": 6, "ypad": 0,
        "tickformat": ",",
    } | options  # fmt: skip


def dot(color: str, size: int = 9) -> dict:
    """A marker with a white ring, so that it stands out from the lines it lies on."""
    return {"color": color, "size": size, "line": {"color": "#ffffff", "width": 1.5}}


def day_list(index: pd.DatetimeIndex) -> list[str]:
    return [f"{day:%Y-%m-%d}" for day in index]
