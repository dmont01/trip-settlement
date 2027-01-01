import shutil
from dataclasses import replace
from datetime import date, datetime

import pytest
from fastapi.testclient import TestClient

from web import app as web_app
from web.source import SourceError

client = TestClient(web_app.app)


@pytest.fixture(autouse=True)
def restore_data():
    """Updating replaces the data in memory, so put it back after each test."""
    names = ("periods", "records", "mileage", "invoices")
    before = {name: getattr(web_app, name) for name in names}
    web_app.invoices = []
    yield
    for name, value in before.items():
        setattr(web_app, name, value)


@pytest.mark.parametrize("path", ["/", "/app.js", "/sections.js", "/style.css"])
def test_page_loads_and_is_checked_for_changes(path):
    response = client.get(path)
    assert response.status_code == 200
    assert response.headers["cache-control"] == "no-cache"


def test_summary_matches_the_trip_detail():
    for period in client.get("/api/periods").json():
        base = f"/api/periods/{period['start']}"
        body = client.get(f"{base}/summary").json()
        summary = body["totals"]
        trips = client.get(f"{base}/trips").json()["trips"]
        complete = [trip for trip in trips if not trip["pending"]]
        assert summary["trips"] == len(complete)
        assert summary["pending"] == len(trips) - len(complete)
        lunches = body["costs"]["lunches"]
        assert summary["net"] == sum(trip["net"] for trip in complete) - lunches


def test_period_without_trips_returns_404():
    assert client.get("/api/periods/2020-01-01/summary").status_code == 404


def test_invalid_date_is_rejected():
    assert client.get("/api/periods/not-a-date/summary").status_code == 422


def test_special_trips_show_their_pay_and_the_usual_rate():
    trips = [
        trip
        for period in client.get("/api/periods").json()
        for trip in client.get(f"/api/periods/{period['start']}/trips").json()["trips"]
    ]
    special = [trip for trip in trips if trip["special"]]
    assert special
    assert all(trip["driver_pay"] != trip["rate"] for trip in special)


def test_update_loads_the_new_trips():
    before = client.get("/api/periods").json()
    result = client.post("/api/update").json()
    after = client.get("/api/periods").json()
    assert result["added"] > 0
    assert result["trips"] == sum(period["trips"] + period["pending"] for period in after)
    assert len(after) > len(before)


def test_a_wrong_sheet_keeps_the_previous_data(monkeypatch):
    before = client.get("/api/periods").json()
    bad = replace(web_app.source, read_rows=lambda: [["not", "a", "trip", "sheet"]])
    monkeypatch.setattr(web_app, "source", bad)
    response = client.post("/api/update")
    assert response.status_code == 422
    assert response.json()["detail"]
    assert client.get("/api/periods").json() == before


def test_nothing_is_updated_by_just_opening_the_page():
    before = client.get("/api/periods").json()
    client.get("/")
    assert client.get("/api/update").status_code in (404, 405)
    assert client.get("/api/periods").json() == before


def test_a_connection_problem_keeps_the_previous_data(monkeypatch):
    def fail():
        raise SourceError("sin conexión")

    before = client.get("/api/periods").json()
    monkeypatch.setattr(web_app, "source", replace(web_app.source, read_rows=fail))
    response = client.post("/api/update")
    assert (response.status_code, response.json()["detail"]) == (502, ["sin conexión"])
    assert client.get("/api/periods").json() == before


def test_private_data_is_saved_and_survives_a_restart(monkeypatch, tmp_path):
    shutil.copy(web_app.source.folder / "rates.csv", tmp_path)
    private = replace(web_app.source, demo=False, folder=tmp_path)
    monkeypatch.setattr(web_app, "source", private)
    assert web_app.load_periods(private) == {}  # nothing has been read yet
    client.post("/api/update")
    assert web_app.load_periods(private) == web_app.periods


def test_updating_the_demo_does_not_change_its_files():
    files = {path: path.read_bytes() for path in web_app.source.folder.iterdir()}
    client.post("/api/update")
    assert files == {path: path.read_bytes() for path in web_app.source.folder.iterdir()}


def test_the_page_can_tell_demo_from_private_data(monkeypatch):
    assert client.get("/api/source").json()["demo"] is True
    monkeypatch.setattr(web_app, "source", replace(web_app.source, demo=False))
    assert client.get("/api/source").json()["demo"] is False


def test_each_month_is_the_sum_of_its_fortnights():
    fortnights = client.get("/api/periods").json()
    months = client.get("/api/periods?by=month").json()
    assert len(months) < len(fortnights)
    for month in months:
        parts = [part for part in fortnights if part["start"][:7] == month["start"][:7]]
        for key in ("trips", "pending", "gross", "costs", "net"):
            assert month[key] == sum(part[key] for part in parts)


def test_month_detail_matches_its_summary():
    [last] = client.get("/api/periods?by=month").json()[-1:]
    base = f"/api/periods/{last['start']}"
    totals = client.get(f"{base}/summary?by=month").json()["totals"]
    trips = client.get(f"{base}/trips?by=month").json()["trips"]
    assert totals == {key: last[key] for key in totals}
    assert len(trips) == totals["trips"] + totals["pending"]


def test_an_unknown_grouping_is_rejected():
    assert client.get("/api/periods?by=week").status_code == 422


@pytest.mark.parametrize("by", ["fortnight", "month"])
def test_summary_compares_with_the_previous_period(by):
    first, second = client.get(f"/api/periods?by={by}").json()[:2]
    changes = client.get(f"/api/periods/{first['start']}/summary?by={by}").json()["changes"]
    assert set(changes.values()) == {None}
    body = client.get(f"/api/periods/{second['start']}/summary?by={by}").json()
    assert body["changes"]["gross"] == round((second["gross"] / first["gross"] - 1) * 100)
    assert body["margin"] == round(second["net"] / second["gross"] * 100)


def last(path, by="fortnight"):
    start = client.get(f"/api/periods?by={by}").json()[-1]["start"]
    return client.get(f"/api/periods/{start}/{path}{'&' if '?' in path else '?'}by={by}")


def test_filtered_totals_are_the_sum_of_their_trips():
    everything = last("trips", "month").json()
    plate = everything["options"]["plate"][0]
    body = last(f"trips?plate={plate}", "month").json()
    assert 0 < len(body["trips"]) < everything["all"] == body["all"]
    assert {trip["plate"] for trip in body["trips"]} == {plate}
    complete = [trip for trip in body["trips"] if not trip["pending"]]
    assert body["totals"]["net"] == sum(trip["net"] for trip in complete)


def test_filters_without_matches_are_empty_not_an_error():
    body = last("trips?client=nobody").json()
    assert (body["trips"], body["totals"]["gross"]) == ([], 0)


def test_vehicle_expenses_match_the_summary():
    summary = last("summary", "month").json()
    vehicles = last("vehicles", "month").json()
    assert summary["expenses"] == sum(row["expenses"] for row in vehicles["vehicles"]) > 0
    assert summary["after_expenses"] == summary["totals"]["net"] - summary["expenses"]
    assert sum(kind["value"] for kind in vehicles["kinds"]) == summary["expenses"]


def test_a_late_trip_moves_only_the_payment():
    days = sorted(web_app.periods)
    first, second = days[0], days[1]
    item = next(i for i in web_app.periods[first] if not i.trip.pending)
    before = [client.get(f"/api/periods/{day}/summary").json() for day in (first, second)]
    late = replace(item, trip=replace(item.trip, pay_date=second))
    web_app.periods = web_app.periods | {first: [late if i is item else i for i in web_app.periods[first]]}
    after = [client.get(f"/api/periods/{day}/summary").json() for day in (first, second)]
    paid = lambda body: sum(driver["value"] for driver in body["drivers"])
    assert [body["totals"] for body in after] == [body["totals"] for body in before]
    assert paid(after[0]) == paid(before[0]) - item.driver_pay
    assert paid(after[1]) == paid(before[1]) + item.driver_pay
    assert client.get(f"/api/periods/{second}/drivers").json()["late"] == 1


def send_invoice(content, kind="application/octet-stream"):
    return client.post("/api/invoices", content=content, headers={"content-type": kind})


def test_an_invoice_is_added_once_and_the_demo_is_not_written():
    files = {path: path.read_bytes() for path in web_app.source.folder.iterdir()}
    content = files[web_app.source.folder / "factura-ejemplo.xml"]
    assert send_invoice(content).json()["added"] is True
    assert send_invoice(content).json()["added"] is False
    assert len(client.get("/api/invoices").json()) == 1
    assert files == {path: path.read_bytes() for path in web_app.source.folder.iterdir()}


def test_uploading_an_invoice_again_corrects_how_it_was_read():
    content = (web_app.source.folder / "factura-ejemplo.xml").read_bytes()
    send_invoice(content)
    right = web_app.invoices
    web_app.invoices = [replace(right[0], gallons=0)]
    assert send_invoice(content).json()["added"] is False
    assert web_app.invoices == right


def test_wrong_or_foreign_uploads_are_rejected():
    assert send_invoice(b"not an invoice").status_code == 422
    assert send_invoice(b"x", "text/plain").status_code == 415
    assert client.get("/api/invoices").json() == []


def test_private_invoices_survive_a_restart(monkeypatch, tmp_path):
    from web.storage import load_invoices
    content = (web_app.source.folder / "factura-ejemplo.xml").read_bytes()
    monkeypatch.setattr(web_app, "source", replace(web_app.source, demo=False, folder=tmp_path))
    send_invoice(content)
    assert load_invoices(tmp_path) == web_app.invoices != []


def test_the_demo_never_asks_the_gps():
    assert client.post("/api/mileage").status_code == 409


def test_a_wrong_tab_keeps_all_the_previous_data(monkeypatch):
    before = client.get("/api/periods").json()
    bad = replace(web_app.source, read_tabs=lambda: {"Créditos": [["otra"]]})
    monkeypatch.setattr(web_app, "source", bad)
    response = client.post("/api/update")
    assert response.status_code == 422
    assert "Créditos" in response.json()["detail"][0]
    assert client.get("/api/periods").json() == before


@pytest.mark.parametrize("path", ["drivers", "personal"])
def test_other_sections_answer(path):
    assert last(path, "month").json()


def test_credits_are_listed():
    assert all(credit["balance"] >= 0 for credit in client.get("/api/credits").json())


class NoSession:
    def __enter__(self):
        return self

    def __exit__(self, *error):
        pass


def scan_with(monkeypatch, tmp_path, files):
    asked = []

    def find_files(session, start, end):
        asked.append((str(start), str(end)))
        yield from files

    monkeypatch.setattr(web_app, "source", replace(web_app.source, demo=False, folder=tmp_path))
    monkeypatch.setattr(web_app, "_today", lambda: date(2027, 1, 1))
    monkeypatch.setattr(web_app.gmail, "open_session", lambda folder, account: NoSession())
    monkeypatch.setattr(web_app.gmail, "find_files", find_files)
    return asked


@pytest.mark.parametrize("query, days", [
    ("when=today", ("2027-01-01", "2027-01-01")),
    ("when=yesterday", ("2026-12-31", "2026-12-31")),
    ("when=day&day=2026-12-05", ("2026-12-05", "2026-12-05")),
])
def test_mail_is_searched_on_the_chosen_days(monkeypatch, tmp_path, query, days):
    asked = scan_with(monkeypatch, tmp_path, [])
    assert client.post(f"/api/gmail/invoices?{query}").status_code == 200
    assert asked == [days]


def test_mail_invoices_are_added_once_and_the_rest_is_reported(monkeypatch, tmp_path):
    content = (web_app.source.folder / "factura-ejemplo.xml").read_bytes()
    file = web_app.gmail.MailFile
    scan_with(monkeypatch, tmp_path, [file("a.xml", content), file("a2.xml", content), file("fotos.zip", b"PK")])
    body = client.post("/api/gmail/invoices?when=today").json()
    assert (body["found"], body["added"], len(body["skipped"])) == (2, 1, 1)
    assert "fotos.zip" in body["skipped"][0]
    assert client.post("/api/gmail/invoices?when=today").json()["added"] == 0
    assert len(client.get("/api/invoices").json()) == 1


def test_what_was_read_before_a_problem_is_kept(monkeypatch, tmp_path):
    content = (web_app.source.folder / "factura-ejemplo.xml").read_bytes()
    scan_with(monkeypatch, tmp_path, [])

    def breaks(*days):
        yield web_app.gmail.MailFile("a.xml", content)
        raise web_app.gmail.GmailError("Se cortó.")

    monkeypatch.setattr(web_app.gmail, "find_files", breaks)
    response = client.post("/api/gmail/invoices?when=today")
    assert response.status_code == 502
    assert "1" in response.json()["detail"][1]
    assert len(client.get("/api/invoices").json()) == 1


def test_the_last_finished_search_of_each_account_is_shown(monkeypatch, tmp_path):
    scan_with(monkeypatch, tmp_path, [])
    now = datetime(2027, 1, 1, 15, 30, tzinfo=web_app.gps.COLOMBIA)
    monkeypatch.setattr(web_app, "_now", lambda: now)
    assert client.get("/api/source").json()["mail_checks"] == {}
    client.post("/api/gmail/invoices?when=today")
    client.post("/api/gmail/invoices?when=yesterday&account=2")
    expected = {"1": {"at": "2027-01-01T15:30:00-05:00", "day": "2027-01-01"},
                "2": {"at": "2027-01-01T15:30:00-05:00", "day": "2026-12-31"}}
    assert client.get("/api/source").json()["mail_checks"] == expected

    def fails(*args):
        raise web_app.gmail.GmailError("Se cortó.")
        yield

    monkeypatch.setattr(web_app, "_now", lambda: now.replace(hour=18))
    monkeypatch.setattr(web_app.gmail, "find_files", fails)
    assert client.post("/api/gmail/invoices?when=today").status_code == 502
    assert client.get("/api/source").json()["mail_checks"] == expected


def test_the_logo_is_only_shown_with_private_data(monkeypatch, tmp_path):
    (tmp_path / "logo.png").write_bytes(b"png")
    monkeypatch.setattr(web_app, "source", replace(web_app.source, folder=tmp_path))
    assert client.get("/api/source").json()["logo"] is False
    assert client.get("/api/logo").status_code == 404
    monkeypatch.setattr(web_app, "source", replace(web_app.source, demo=False))
    assert client.get("/api/source").json()["logo"] is True
    assert client.get("/api/logo").content == b"png"
    (tmp_path / "logo.png").unlink()
    assert client.get("/api/source").json()["logo"] is False
    assert client.get("/api/logo").status_code == 404


def test_a_date_is_needed_for_one_day(monkeypatch, tmp_path):
    scan_with(monkeypatch, tmp_path, [])
    assert client.post("/api/gmail/invoices?when=day").status_code == 422


def test_the_demo_never_uses_gmail_or_writes_a_sheet():
    body = client.get("/api/source").json()
    assert (body["gmail"], body["mail_checks"]) == ([], {})
    for path in ("gmail/connect", "gmail/invoices?when=today", "invoices/sheet"):
        assert client.post(f"/api/{path}").status_code == 409


def test_the_sheet_button_sends_every_invoice(monkeypatch):
    sent = []
    monkeypatch.setattr(web_app, "source", replace(web_app.source, save_to_sheet=lambda i: sent.append(i) or {"invoices": 3, "tolls": 1}))
    assert client.post("/api/invoices/sheet").json() == {"invoices": 3, "tolls": 1}
    assert sent == [web_app.invoices]


def test_another_website_cannot_press_the_buttons():
    assert client.post("/api/update", headers={"sec-fetch-site": "cross-site"}).status_code == 403
    assert client.post("/api/update", headers={"sec-fetch-site": "same-origin"}).status_code == 200


def test_tolls_are_compared_without_changing_the_trips():
    before = last("summary", "month").json()
    web_app.invoices = web_app.load_invoices(web_app.source.folder)
    assert last("summary", "month").json() == before
    body = last("tolls", "month").json()
    billed = {row["plate"]: row for row in body["vehicles"]}
    assert billed["DEMO-01"]["difference"] < 0 < billed["DEMO-01"]["passes"]
    assert (billed["DEMO-09"]["noted"], billed["DEMO-09"]["passes"]) == (0, 2)
    assert billed["DEMO-03"]["difference"] is None
    for name in ("noted", "passes", "billed"):
        assert sum(row[name] for row in body["vehicles"]) == sum(row[name] for row in body["days"])


def test_only_the_chosen_account_is_searched(monkeypatch, tmp_path):
    scan_with(monkeypatch, tmp_path, [])
    opened = []
    monkeypatch.setattr(web_app.gmail, "open_session", lambda folder, account: opened.append(account) or NoSession())
    for name in ("gmail_client.json", "gmail_token.json", "gmail_client_2.json"):
        (tmp_path / name).write_text("{}")
    assert client.get("/api/source").json()["gmail"] == ["on", "ready"]
    for query in ("", "&account=1", "&account=2"):
        assert client.post(f"/api/gmail/invoices?when=today{query}").status_code == 200
    assert opened == [1, 1, 2]
    assert client.post("/api/gmail/invoices?when=today&account=3").status_code == 422


def test_invoices_of_a_vehicle_without_trips_get_its_plate(monkeypatch):
    content = (web_app.source.folder / "factura-ejemplo.xml").read_bytes().replace(b"DEMO-01", b"DEMO-09")
    send_invoice(content)
    assert web_app.invoices[0].plate == ""
    monkeypatch.setattr(web_app, "source", replace(web_app.source, other_plates=("DEMO-09",)))
    send_invoice(content)
    assert [i.plate for i in web_app.invoices] == ["DEMO-09"]


@pytest.mark.parametrize("query, account", [("", 1), ("?account=1", 1), ("?account=2", 2)])
def test_each_connect_button_opens_its_own_account(monkeypatch, tmp_path, query, account):
    scan_with(monkeypatch, tmp_path, [])
    opened = []
    monkeypatch.setattr(web_app.gmail, "connect", lambda folder, number: opened.append(number))
    assert client.post(f"/api/gmail/connect{query}").status_code == 200
    assert opened == [account]


def test_an_account_that_does_not_exist_is_rejected(monkeypatch, tmp_path):
    scan_with(monkeypatch, tmp_path, [])
    assert client.post("/api/gmail/connect?account=3").status_code == 422
