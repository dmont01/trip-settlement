import json

import pytest
import requests

from web.source import SourceError, google_rows, google_tabs, load_source


class FakeSession:
    def __init__(self, status=200, body=None, error=None):
        self.status, self.body, self.error = status, body, error

    def get(self, url, **options):
        self.url = url
        if self.error:
            raise self.error
        response = requests.Response()
        response.status_code = self.status
        response._content = json.dumps(self.body or {}).encode()
        return response


def write_settings(folder, **changes):
    settings = {"spreadsheet_id": "abc", "sheet_name": "Registros", "lunch_per_day": 15_000}
    folder.joinpath("settings.json").write_text(json.dumps(settings | changes), encoding="utf-8")


def test_reads_the_rows_of_the_named_sheet():
    session = FakeSession(body={"values": [["a"], ["b"]]})
    assert google_rows(session, "abc", "Hoja 1") == [["a"], ["b"]]
    assert session.url.endswith("/spreadsheets/abc/values/%27Hoja%201%27")


@pytest.mark.parametrize(
    "session, message",
    [
        (FakeSession(403), "compartida"),
        (FakeSession(404), "settings.json"),
        (FakeSession(400), "pestaña"),
        (FakeSession(500), "500"),
        (FakeSession(error=requests.ConnectionError("secret detail")), "Internet"),
    ],
)
def test_google_problems_are_explained(session, message):
    with pytest.raises(SourceError, match=message) as error:
        google_rows(session, "abc", "Registros")
    assert "secret detail" not in str(error.value)


def test_private_source_uses_its_own_settings(tmp_path):
    write_settings(tmp_path)
    source = load_source("private", tmp_path)
    assert not source.demo
    assert source.folder == tmp_path
    assert source.lunch_per_day == 15_000


def test_missing_key_is_explained_without_calling_google(tmp_path):
    write_settings(tmp_path)
    with pytest.raises(SourceError, match="credentials.json"):
        load_source("private", tmp_path).read_rows()


@pytest.mark.parametrize("lunch", [15_000.5, -1, "15000", True, None])
def test_lunch_must_be_whole_pesos(tmp_path, lunch):
    write_settings(tmp_path, lunch_per_day=lunch)
    with pytest.raises(SourceError, match="lunch_per_day"):
        load_source("private", tmp_path)


def test_private_mode_without_settings_does_not_fall_back_to_the_demo(tmp_path):
    with pytest.raises(SourceError, match="settings.json"):
        load_source("private", tmp_path)


def test_an_unknown_mode_is_an_error(tmp_path):
    with pytest.raises(SourceError, match="TRIP_DATA"):
        load_source("real", tmp_path)


def test_only_known_tabs_and_columns_are_read():
    asked = []

    class Session(FakeSession):
        def get(self, url, **options):
            asked.append(url)
            self.body = (
                {"sheets": [{"properties": {"title": name}} for name in ("Conductores", "Préstamos")]}
                if "fields=" in url else
                {"values": [["Nombre Conductor", "N° Documento", "Vencimiento ARL"], ["Ana", "123", "2027-01-01"]]})
            return super().get(url, **options)

    tabs = google_tabs(Session(), "abc")
    assert tabs == {"Conductores": [["Nombre Conductor", "Vencimiento ARL"], ["Ana", "2027-01-01"]]}
    assert len(asked) == 2
