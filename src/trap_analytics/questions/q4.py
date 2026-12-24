import pandas as pd

from ..answer import Answer, CannotAnswer
from ..charts import axis, panels
from ..data import sample_traps, with_reliable_climate
from ..plotting import BLUE


def answer(data: pd.DataFrame, n_traps: int = 5, seed: int | None = None) -> Answer:
    pooled = data["Temperature"].corr(data["Humidity"])
    reliable, note = with_reliable_climate(data)
    per_trap = pd.Series(
        {
            trap: rows["Temperature"].corr(rows["Humidity"])
            for trap, rows in reliable.groupby("Name")
        },
        name="Correlation",
    ).dropna()
    if per_trap.empty:
        raise CannotAnswer("No trap has a week of varying temperatures and humidities.")
    weakest = per_trap.abs().idxmin()

    traps = sample_traps(data, n_traps, seed)
    chosen = [data[data["Name"] == trap] for trap in traps]
    correlation = [rows["Temperature"].corr(rows["Humidity"]) for rows in chosen]
    figure = panels(
        [(f"Trap {trap}", f"Humidity (%), r = {r:.2f}") for trap, r in zip(traps, correlation)],
        260,
        same_y=True,
    )
    for panel, (trap, rows) in enumerate(zip(traps, chosen)):
        figure.add_scatter(
            x=rows["Temperature"], y=rows["Humidity"], yaxis=axis(panel), mode="markers",
            marker={"color": BLUE, "size": 6, "opacity": 0.35}, showlegend=False,
            customdata=rows["Timestamp"].dt.strftime("%d %B, %H:%M"),
            hovertemplate=f"<b>%{{x:.1f}} °C, %{{y:.0f}}%</b><br>Trap {trap}, %{{customdata}}"
            "<extra></extra>",
        )  # fmt: skip
    figure.update_layout(hovermode="closest")
    figure.update_yaxes(fixedrange=False)
    figure.update_xaxes(title_text="Temperature (°C)")

    return Answer(
        f"{'Humidity falls as temperature rises' if pooled < 0 else 'They rise together'}: "
        f"r = {pooled:.2f} over all readings. Within single traps the median is "
        f"{per_trap.median():.2f}, and the weakest link is {per_trap[weakest]:.2f} "
        f"(trap {weakest}).",
        [note] if note else [],
        tables={
            "Correlation in each trap": per_trap.sort_values().rename_axis("Trap").reset_index()
        },
        figures={"Temperature and humidity; each dot is one hourly reading": figure},
    )
