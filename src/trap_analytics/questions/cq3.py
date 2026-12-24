import pandas as pd

from ..answer import Answer, CannotAnswer
from ..data import ITALY, weekly_groups


def busy_weeks(data: pd.DataFrame, more_than: int) -> pd.DataFrame:
    """Trap-weeks above a catch, with that week's average temperature and humidity."""
    weekly = data.groupby(weekly_groups(data)).agg(
        {"Counts": "sum", "Humidity": "mean", "Temperature": "mean"}
    )
    return weekly[weekly["Counts"] > more_than].reset_index()


def answer(data: pd.DataFrame, more_than: int = 100) -> Answer:
    italian = ITALY.select(data)
    if italian.empty:
        raise CannotAnswer("No trap in this dataset is in Italy.")
    weeks = busy_weeks(italian, more_than)
    if weeks.empty:
        raise CannotAnswer(f"No Italian trap caught more than {more_than} insects in a week.")

    humidity, temperature = weeks["Humidity"], weeks["Temperature"]
    return Answer(
        f"Humidity averaged {humidity.mean():.1f}% (standard deviation {humidity.std():.1f}) and "
        f"temperature {temperature.mean():.1f} °C (standard deviation {temperature.std():.1f}), "
        f"over {len(weeks)} weeks with more than {more_than} insects in "
        f"{weeks['Name'].nunique()} of {italian['Name'].nunique()} Italian traps.",
        tables={
            f"Weeks above {more_than} insects": weeks.rename(
                columns={
                    "Name": "Trap",
                    "Counts": "Insects",
                    "Humidity": "Humidity (%)",
                    "Temperature": "Temperature (°C)",
                }
            )
        },
    )
