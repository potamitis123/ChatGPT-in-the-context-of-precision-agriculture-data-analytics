import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import pytest

# Trap: latitude, longitude, insects per night-time hour.
TRAPS = {
    213: (39.60, 22.40, 4),
    217: (39.605, 22.40, 4),  # 0.6 km from 213
    300: (39.70, 22.50, 0),
    301: (40.50, 23.00, 1),
    302: (38.00, 23.70, 2),
    400: (44.70, 10.80, 6),  # Italy
}


@pytest.fixture(scope="session")
def traps() -> pd.DataFrame:
    """Four weeks of hourly readings that follow a daily cycle, in the format of the real data."""
    time = pd.date_range("2023-06-01", periods=28 * 24, freq="h")
    warmth = np.sin((time.hour - 9) / 24 * 2 * np.pi)
    noise = np.random.default_rng(0)
    frames = []
    for name, (lat, long, rate) in TRAPS.items():
        night = (time.hour >= 21) | (time.hour <= 4)
        frames.append(
            pd.DataFrame(
                {
                    "Timestamp": time,
                    "Counts": noise.poisson(rate, len(time)) * night,
                    "Temperature": 24 + 9 * warmth + noise.normal(0, 1, len(time)),
                    "Humidity": 60 - 20 * warmth + noise.normal(0, 2, len(time)),
                    "Lat": lat,
                    "Long": long,
                    "Name": name,
                }
            )
        )
    return pd.concat(frames, ignore_index=True)


@pytest.fixture
def csv(traps, tmp_path):
    path = tmp_path / "traps.csv"
    traps.to_csv(path, index=False)
    return path


@pytest.fixture(autouse=True)
def close_figures():
    yield
    plt.close("all")
