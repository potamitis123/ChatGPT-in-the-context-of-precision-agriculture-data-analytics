import io
import json
import zipfile

import pandas as pd
import pytest
import requests

from trap_analytics import insectronics


@pytest.fixture
def server(monkeypatch):
    """Answer requests from memory: set `server.body` and read back `server.calls`."""

    class Server:
        body, status, error, calls = b"", 200, None, []

        def get(self, url, params, **_):
            self.calls.append((url, params))
            if self.error:
                raise self.error
            response = requests.Response()
            response.status_code, response.raw = self.status, io.BytesIO(self.body)
            return response

    server = Server()
    server.calls = []
    monkeypatch.setenv("INSECTRONICS_API_KEY", "test-key")
    monkeypatch.setattr(requests, "get", server.get)
    return server


def test_measurements_have_device_columns_and_time(server):
    server.body = json.dumps(
        {"device": {"id": "D1"}, "measurements": {"0": {"Temp": 12.5}, "3600": {"Temp": 13}}}
    ).encode()
    table = insectronics.get_measurements("D1", "2023-02-16", "2023-02-20")
    assert table.columns.tolist() == ["id", "Temp", "timestamp"]
    assert table["timestamp"].tolist() == [pd.Timestamp(0), pd.Timestamp("1970-01-01 01:00")]
    assert server.calls == [
        (
            "https://insectronics.net/api/v1/get_device/D1",
            {"from": "2023-02-16", "to": "2023-02-20", "token": "test-key"},
        )
    ]


def test_files_are_unpacked(server, tmp_path):
    archive = io.BytesIO()
    with zipfile.ZipFile(archive, "w") as file:
        file.writestr("b.wav", b"2")
        file.writestr("a.wav", b"1")
    server.body = archive.getvalue()
    paths = insectronics.download_files("D1", tmp_path)
    assert [(path.name, path.read_bytes()) for path in paths] == [("a.wav", b"1"), ("b.wav", b"2")]


@pytest.mark.parametrize(
    "failure", [{"status": 403}, {"error": requests.ConnectionError("test-key")}]
)
def test_errors_do_not_reveal_the_key(server, failure):
    for name, value in failure.items():
        setattr(server, name, value)
    with pytest.raises(insectronics.InsectronicsError) as error:
        insectronics.get_measurements("D1")
    assert "test-key" not in str(error.value)


def test_a_missing_key_is_explained(monkeypatch):
    monkeypatch.delenv("INSECTRONICS_API_KEY", raising=False)
    with pytest.raises(insectronics.InsectronicsError, match="INSECTRONICS_API_KEY"):
        insectronics.get_measurements("D1")
