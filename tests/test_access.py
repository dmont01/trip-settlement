import subprocess
import sys

import pytest
from fastapi.testclient import TestClient

from scripts import create_access_key
from web import app as web_app
from web.access import FILE, RequireKey, create_key

PERIOD = "/api/periods/2026-12-01/summary"
SUMMARY = ["/api/source", "/api/day", "/api/days?start=2026-12-01&end=2026-12-15", "/api/periods", "/api/periods?by=month", PERIOD]
PHONE = "https://computer.example.ts.net"


@pytest.fixture
def protected(tmp_path):
    """The real app behind the key, with demo data and a key of its own."""
    return RequireKey(web_app.app, tmp_path)


@pytest.fixture
def phone(protected):
    return TestClient(protected, base_url=PHONE)


def bearer(key: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {key}"}


@pytest.mark.parametrize("host", ["http://127.0.0.1:8000", "http://localhost:8000"])
def test_this_computer_works_as_always_without_a_key(protected, host):
    local = TestClient(protected, base_url=host)
    for path in ["/", "/api/credits", *SUMMARY]:
        assert local.get(path).status_code == 200


@pytest.mark.parametrize("path", ["/", "/app.js", "/docs", "/openapi.json", "/api/logo", "/api/unknown", *SUMMARY])
def test_nothing_answers_from_outside_without_the_key(phone, tmp_path, path):
    assert phone.get(path).status_code == 401  # no key was ever created
    create_key(tmp_path)
    for headers in ({}, bearer(""), bearer("AAAA-BBBB-CCCC-DDDD-EEEE-FFFF"), {"Authorization": "Basic abc"}):
        answer = phone.get(path, headers=headers)
        assert answer.status_code == 401
        assert set(answer.json()) == {"detail"}


def test_the_key_opens_the_same_summary(phone, tmp_path):
    key = create_key(tmp_path)
    for path in SUMMARY:
        answer = phone.get(path, headers=bearer(key))
        assert answer.status_code == 200
        assert answer.json() == TestClient(web_app.app).get(path).json()
    typed_by_hand = key.replace("-", " ").lower()
    assert phone.get(PERIOD, headers=bearer(typed_by_hand)).status_code == 200


@pytest.mark.parametrize("path", [
    "/", "/docs", "/api/logo", "/api/credits", "/api/invoices", "/api/periods/2026-12-01/trips",
    "/api/periods/2026-12-01/personal", PERIOD + "/", PERIOD + "/../trips", "/api/periods/%2e%2e/credits",
])
def test_the_key_only_opens_the_summary(phone, tmp_path, path):
    assert phone.get(path, headers=bearer(create_key(tmp_path))).status_code == 403


@pytest.mark.parametrize("path", ["/api/update", "/api/invoices", "/api/gmail/connect", "/api/mileage", PERIOD])
def test_no_button_works_from_outside(phone, tmp_path, path):
    assert phone.post(path, headers=bearer(create_key(tmp_path))).status_code == 403


@pytest.mark.parametrize("header", ["X-Forwarded-For", "X-Forwarded-Host", "Forwarded", "Tailscale-User-Login"])
def test_the_tunnel_cannot_pass_for_this_computer(protected, header):
    disguised = TestClient(protected, base_url="http://localhost")
    assert disguised.get("/api/periods", headers={header: "127.0.0.1"}).status_code == 401


@pytest.mark.parametrize("host", ["", "localhost.example.com", "127.0.0.1.example.com", "192.168.1.5:8000"])
def test_another_name_is_not_this_computer(protected, host):
    assert TestClient(protected).get("/api/periods", headers={"Host": host}).status_code == 401


def test_a_new_key_or_a_deleted_one_counts_at_once(phone, tmp_path):
    old, new = create_key(tmp_path), create_key(tmp_path)
    assert old != new
    assert phone.get(PERIOD, headers=bearer(old)).status_code == 401
    assert phone.get(PERIOD, headers=bearer(new)).status_code == 200
    (tmp_path / FILE).unlink()
    assert phone.get(PERIOD, headers=bearer(new)).status_code == 401


def test_the_computer_keeps_only_the_fingerprint(tmp_path):
    key = create_key(tmp_path)
    saved = (tmp_path / FILE).read_text()
    assert len(saved) == 64
    assert key not in saved and key.replace("-", "") not in saved


def test_the_script_asks_before_replacing_a_key(monkeypatch, tmp_path, capsys):
    assert create_access_key.main(tmp_path) == 0
    first = (tmp_path / FILE).read_text()
    monkeypatch.setattr("builtins.input", lambda _: "")
    assert create_access_key.main(tmp_path) == 0
    assert (tmp_path / FILE).read_text() == first
    monkeypatch.setattr("builtins.input", lambda _: "si")
    assert create_access_key.main(tmp_path) == 0
    assert (tmp_path / FILE).read_text() != first
    assert first not in capsys.readouterr().out


def test_private_data_always_starts_behind_the_key(tmp_path):
    """In another process, because the app chooses its data when it starts."""
    (tmp_path / "settings.json").write_text('{"spreadsheet_id": "x", "sheet_name": "x", "lunch_per_day": 0}')
    code = f"""
import os, pathlib
os.environ["TRIP_DATA"] = "private"
from web import source
source.load_source.__defaults__ = (pathlib.Path({str(tmp_path)!r}),)  # never the real folder
from fastapi.testclient import TestClient
from web.app import app, source as used
assert used.folder == pathlib.Path({str(tmp_path)!r}) and not used.demo
print(TestClient(app, base_url={PHONE!r}).get("/api/periods").status_code,
      TestClient(app, base_url="http://127.0.0.1").get("/api/periods").status_code)
"""
    done = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, cwd=create_access_key.ROOT)
    assert done.stdout.split() == ["401", "200"], done.stderr
