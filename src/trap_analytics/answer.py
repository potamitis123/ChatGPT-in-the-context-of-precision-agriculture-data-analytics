"""What every question returns."""

from dataclasses import dataclass, field

import pandas as pd
import plotly.graph_objects as go


@dataclass
class Answer:
    """A written answer plus the evidence behind it, keyed by a short caption."""

    text: str
    notes: list[str] = field(default_factory=list)
    tables: dict[str, pd.DataFrame] = field(default_factory=dict)
    figures: dict[str, go.Figure] = field(default_factory=dict)


class CannotAnswer(ValueError):
    """The dataset does not contain what the question asks about."""
