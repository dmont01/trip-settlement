import os

import pytest

from scripts import start_dashboard


@pytest.fixture
def calls(monkeypatch):
    """Record what would be opened or started, without doing it."""
    made = {"opened": [], "served": []}
    monkeypatch.setenv("TRIP_DATA", "demo")  # restored after each test
    monkeypatch.setattr(start_dashboard.webbrowser, "open", made["opened"].append)
    monkeypatch.setattr(start_dashboard, "open_when_ready", lambda: None)
    monkeypatch.setattr(
        start_dashboard.uvicorn, "run",
        lambda app, **options: made["served"].append((os.environ["TRIP_DATA"], options["host"])))
    return made


def test_it_starts_with_private_data_only_for_this_computer(calls, monkeypatch):
    monkeypatch.setattr(start_dashboard, "port_in_use", lambda: False)
    assert start_dashboard.main() == 0
    assert calls["served"] == [("private", "127.0.0.1")]


def test_a_second_click_only_opens_the_page(calls, monkeypatch):
    monkeypatch.setattr(start_dashboard, "port_in_use", lambda: True)
    monkeypatch.setattr(start_dashboard, "shows_private_data", lambda: True)
    assert start_dashboard.main() == 0
    assert calls == {"opened": [start_dashboard.URL], "served": []}


def test_it_does_not_open_the_demo_or_another_program(calls, monkeypatch):
    monkeypatch.setattr(start_dashboard, "port_in_use", lambda: True)
    monkeypatch.setattr(start_dashboard, "shows_private_data", lambda: False)
    assert start_dashboard.main() == 1
    assert calls == {"opened": [], "served": []}
