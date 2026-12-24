"""Client for the INSECTRONICS API, which serves the readings and files of a device.

The key is read from the environment variable INSECTRONICS_API_KEY.
"""

import os
import tempfile
import zipfile
from pathlib import Path

import pandas as pd
import requests

API_URL = "https://insectronics.net/api/v1"
KEY_VARIABLE = "INSECTRONICS_API_KEY"


class InsectronicsError(RuntimeError):
    pass


def get_measurements(device: str, start: str | None = None, end: str | None = None):
    """Readings of a device between two dates, one row per timestamp.

    The columns are the fields that describe the device, then the measurements, then `timestamp`.
    """
    with _get("get_device", device, start, end) as response:
        payload = response.json()
    measurements = pd.DataFrame(
        [
            values | {"timestamp": pd.to_datetime(int(seconds), unit="s")}
            for seconds, values in payload["measurements"].items()
        ]
    )
    info = pd.DataFrame([payload["device"]] * len(measurements))
    return pd.concat([info, measurements], axis=1)


def download_files(
    device: str, folder, start: str | None = None, end: str | None = None
) -> list[Path]:
    """Download a device's recordings or images into a folder and return their paths."""
    folder = Path(folder)
    with _get("get_binaries", device, start, end) as response, tempfile.TemporaryFile() as file:
        for chunk in response.iter_content(chunk_size=1 << 16):
            file.write(chunk)
        with zipfile.ZipFile(file) as archive:
            return sorted(
                Path(archive.extract(member, folder))
                for member in archive.infolist()
                if not member.is_dir()
            )


def _get(endpoint: str, device: str, start: str | None, end: str | None) -> requests.Response:
    token = os.environ.get(KEY_VARIABLE)
    if not token:
        raise InsectronicsError(f"Set the environment variable {KEY_VARIABLE} to your API key.")
    params = {"from": start, "to": end, "token": token}
    try:
        response = requests.get(
            f"{API_URL}/{endpoint}/{device}", params=params, stream=True, timeout=60
        )
    except requests.RequestException as error:
        # `requests` puts the full URL in its messages, and that URL contains the key.
        raise InsectronicsError(f"No answer from the API: {type(error).__name__}") from None
    if not response.ok:
        response.close()
        raise InsectronicsError(f"The API answered {response.status_code} for device {device}.")
    return response
