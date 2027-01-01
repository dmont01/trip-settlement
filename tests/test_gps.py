import json
from datetime import date

import pytest
import requests

from scripts import check_gps_mileage as script
from web import gps

IMEI = "000000000000001"
ACCESS = {"account": "demo", "secret_key": "fictional-key", "imei": IMEI}
EMPTY = {"account": "", "secret_key": "", "imei": ""}
SETTINGS = {"host": "gps.example", "trucks": {"camion-1": ACCESS, "camion-2": EMPTY}}
TRUCK = {"host": "gps.example", **ACCESS}


class FakeSession:
    """Answers without using the Internet and remembers what was asked."""

    def __init__(self, data=None, status=200, error=None):
        self.data, self.status_code, self.error = data, status, error
        self.calls = []

    def _send(self, url, **options):
        self.calls.append((url, options))
        if self.error:
            raise self.error
        return self

    get = post = _send

    def json(self):
        return self.data

    def __enter__(self):
        return self

    def __exit__(self, *_):
        pass


def write(tmp_path, settings):
    path = tmp_path / "gps.json"
    path.write_text(json.dumps(settings), encoding="utf-8")
    return path


def test_signature_follows_the_documentation():
    # md5("secret") = 5ebe2294ecd0e0f08eab7690d2a6ee69
    import hashlib
    expected = hashlib.md5(b"5ebe2294ecd0e0f08eab7690d2a6ee69100").hexdigest()
    assert gps.sign("secret", 100) == expected


def test_day_starts_at_midnight_in_colombia():
    start, end = gps.day_limits(date(2026, 1, 1))
    assert start == 1767243600  # 2026-01-01 05:00 UTC
    assert end - start == 86_399


def test_token_request_does_not_send_the_key():
    session = FakeSession({"code": 0, "accessToken": "token"})
    assert gps.get_token(session, TRUCK, 100) == "token"
    [(url, options)] = session.calls
    assert url == "https://gps.example/api/auth"
    assert options["allow_redirects"] is False
    assert "fictional-key" not in str(options)


def test_mileage_of_one_day():
    session = FakeSession({"code": 0, "miles": 123.4, "runTime": 7260})
    assert gps.get_mileage(session, TRUCK, "token", date(2026, 1, 1)) == (123.4, 7260)
    [(url, options)] = session.calls
    assert url == "https://gps.example/api/device/miles"
    assert options["params"] == {"imei": IMEI, "startTime": 1767243600, "endTime": 1767329999}


def test_a_day_without_movement_is_zero():
    session = FakeSession({"code": 0, "miles": 0})
    assert gps.get_mileage(session, TRUCK, "token", date(2026, 1, 1)) == (0, 0)


def test_a_missing_distance_is_not_zero():
    with pytest.raises(gps.GpsError, match="sin kilómetros"):
        gps.get_mileage(FakeSession({"code": 0}), TRUCK, "token", date(2026, 1, 1))


@pytest.mark.parametrize("session", [
    FakeSession({"code": 10004, "result": "fictional-key"}),
    FakeSession(status=302),
    FakeSession(error=requests.ConnectionError("fictional-key")),
])
def test_problems_are_explained_without_the_key(session):
    with pytest.raises(gps.GpsError) as problem:
        gps.get_token(session, TRUCK, 100)
    assert "fictional-key" not in str(problem.value)


def test_mileage_problem_shows_the_reason_but_covers_private_values():
    session = FakeSession({"code": 57019, "result": "device 000000000000001 of demo: no access"})
    with pytest.raises(gps.GpsError) as problem:
        gps.get_mileage(session, TRUCK, "token", date(2026, 1, 1))
    assert "57019: device *** of ***: no access" in str(problem.value)


def test_each_truck_uses_its_own_account(tmp_path):
    other = {"account": "other", "secret_key": "other-key", "imei": "2"}
    path = write(tmp_path, {"host": "gps.example", "trucks": {"camion-1": ACCESS, "camion-2": other}})
    assert gps.read_truck(path, "camion-1") == TRUCK
    assert gps.read_truck(path, "camion-2") == {"host": "gps.example", **other}


def test_an_empty_truck_does_not_stop_the_other(tmp_path):
    path = write(tmp_path, SETTINGS)
    assert gps.read_truck(path, "camion-1") == TRUCK
    with pytest.raises(gps.GpsError, match="Falta «account» de camion-2"):
        gps.read_truck(path, "camion-2")


def test_missing_settings_are_reported(tmp_path):
    with pytest.raises(gps.GpsError, match="no está bien escrito"):
        gps.read_truck(tmp_path / "gps.json", "camion-1")


@pytest.mark.parametrize("arguments, message", [
    ([], "Indica el camión"),
    (["camion-9", "2026-01-01"], "no está en gps.json"),
    (["camion-1", "01/01/2026"], "año-mes-día"),
])
def test_wrong_arguments_are_explained(tmp_path, monkeypatch, capsys, arguments, message):
    monkeypatch.setattr(script, "SETTINGS", write(tmp_path, SETTINGS))
    assert script.main(arguments) == 1
    assert message in capsys.readouterr().out


def test_shows_the_result(tmp_path, monkeypatch, capsys):
    session = FakeSession({"code": 0, "accessToken": "token", "miles": 123.4, "runTime": 7260})
    monkeypatch.setattr(script, "SETTINGS", write(tmp_path, SETTINGS))
    monkeypatch.setattr(script.requests, "Session", lambda: session)
    assert script.main(["camion-1", "2026-01-01"]) == 0
    assert "123.4 km, 2 h 1 min" in capsys.readouterr().out


TODAY = date(2026, 1, 4)


def fetch(tmp_path, session, known=(), settings=SETTINGS, plates=("DEMO",)):
    path = write(tmp_path, settings)
    return gps.fetch_missing(
        path, list(known), plates, date(2026, 1, 1), TODAY, lambda: session, lambda _: None)


def test_only_finished_days_that_are_missing_are_asked(tmp_path):
    session = FakeSession({"code": 0, "accessToken": "token", "miles": 1.5})
    known = [gps.DayMileage(date(2026, 1, 2), "DEMO", 7)]
    found, _ = fetch(tmp_path, session, known)
    assert [(i.day.day, i.meters) for i in found] == [(1, 1500), (3, 1500)]


def test_a_truck_without_data_is_reported_and_the_other_continues(tmp_path):
    found, [problem] = fetch(tmp_path, FakeSession({"code": 0, "accessToken": "t", "miles": 1}))
    assert len(found) == 3
    assert "camion-2" in problem


def test_days_without_distance_are_not_saved_as_zero(tmp_path):
    found, problems = fetch(tmp_path, FakeSession({"code": 0, "accessToken": "t"}))
    assert found == []
    assert "3 días" in problems[0]


def test_an_unknown_plate_asks_for_it(tmp_path):
    session = FakeSession({"code": 0, "accessToken": "t", "miles": 1})
    found, problems = fetch(tmp_path, session, plates=["OTHER"])
    assert (found, session.calls) == ([], [])
    assert "plate" in problems[0]


def test_mileage_survives_being_saved(tmp_path):
    rows = [gps.DayMileage(date(2026, 1, 1), "A", 0), gps.DayMileage(date(2026, 1, 2), "A", 1234)]
    gps.save_mileage(tmp_path / "m.csv", reversed(rows))
    assert gps.load_mileage(tmp_path / "m.csv") == rows
