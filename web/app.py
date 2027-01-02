"""Web layer: turns HTTP requests into calls to the settlement package."""

import os
from collections.abc import Iterable
from dataclasses import asdict
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Annotated, Literal

from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from settlement.credits import credit_statuses
from settlement.day import day_reports, day_to_show
from settlement.expenses import Expense, expense_total, expenses_between, totals_by_kind
from settlement.fleet import vehicle_results
from settlement.invoices import Invoice, InvoiceError, billed_by_vehicle, fills_with_invoices, read_invoice
from settlement.periods import month_period, settlement_period
from settlement.rates import DriverRate, merge_rates
from settlement.records import Records, read_records
from settlement.sheet import read_sheet
from settlement.summary import (
    SettledTrip,
    changes,
    cost_breakdown,
    group_by_period,
    margin_percent,
    matching,
    paid_between,
    rank_by,
    settle,
    totals,
)
from settlement.table import SheetError
from settlement.tolls import compare_tolls, read_tolls
from settlement.trips import Trip, load_rates, load_trips, save_trips
from web import gmail, gps
from web.access import RequireKey
from web.source import Source, SourceError, load_source, saved_tabs
from web.storage import load_invoices, load_mail_checks, save_invoices, save_mail_check, save_tabs

ROOT = Path(__file__).resolve().parent.parent
MAX_UPLOAD = 10_000_000  # bytes of one invoice file

app = FastAPI(title="Trip Settlement Dashboard")

# The demo is the default. Private data must be asked for: TRIP_DATA=private
source = load_source(os.environ.get("TRIP_DATA", "demo"))
if not source.demo:
    # Real data is for this computer. From outside, only the summary and only with the key.
    app.add_middleware(RequireKey, folder=source.folder)


@app.middleware("http")
async def only_this_page(request: Request, call_next):
    """Another website open in the browser cannot press this app's buttons."""
    if request.method == "POST" and request.headers.get("sec-fetch-site", "same-origin") != "same-origin":
        return JSONResponse({"detail": ["Petición no permitida"]}, status_code=403)
    return await call_next(request)


def _periods_from(
    trips: list[Trip], origin: Source, sheet_rates: Iterable[DriverRate] = (),
) -> dict[date, list[SettledTrip]]:
    rates = merge_rates(load_rates(origin.folder / "rates.csv"), sheet_rates)
    return group_by_period(settle(trips, rates))


def load_periods(origin: Source, sheet_rates: Iterable[DriverRate] = ()) -> dict[date, list[SettledTrip]]:
    path = origin.folder / "trips.csv"
    if not origin.demo and not path.exists():
        return {}  # the private sheet has not been read yet
    return _periods_from(load_trips(path), origin, sheet_rates)


# Loaded at startup: invalid data stops the app instead of showing wrong totals.
# After that, only the buttons replace it.
records: Records = read_records(saved_tabs(source.folder))
periods = load_periods(source, records.rates)
mileage = gps.load_mileage(source.folder / "mileage.csv")
invoices = load_invoices(source.folder)


Grouping = Literal["fortnight", "month"]


def _now() -> datetime:
    return datetime.now(gps.COLOMBIA)


def _today() -> date:
    return _now().date()


def _all_trips() -> list[SettledTrip]:
    return [item for items in periods.values() for item in items]


def _period(by: Grouping):
    return month_period if by == "month" else settlement_period


def _grouped(by: Grouping) -> dict[date, list[SettledTrip]]:
    return periods if by == "fortnight" else group_by_period(_all_trips(), month_period)


def _trips_in(start: date, by: Grouping) -> list[SettledTrip]:
    groups = _grouped(by)
    if start not in groups:
        raise HTTPException(status_code=404, detail=f"No trips for period {start}")
    return groups[start]


def _expenses_in(start: date, by: Grouping) -> list[Expense]:
    return expenses_between(records.expenses, start, _period(by)(start)[1])


def _documents(documents) -> list[dict]:
    today = _today()
    return [{**asdict(d), "status": d.status(today)} for d in documents]


def _has_logo() -> bool:
    """The logo names the company, so the public demo never shows it."""
    return not source.demo and (source.folder / "logo.png").exists()


@app.get("/api/logo")
def logo() -> FileResponse:
    if not _has_logo():
        raise HTTPException(status_code=404, detail="No logo")
    return FileResponse(source.folder / "logo.png", media_type="image/png", headers={"Cache-Control": "no-cache"})


@app.get("/api/source")
def data_source() -> dict:
    """What the page can show. Personal movements appear only if the tab exists."""
    return {
        "demo": source.demo,
        "logo": _has_logo(),
        "gps": not source.demo and (source.folder / "gps.json").exists(),
        "personal": bool(records.movements),
        "gmail": [] if source.demo else [gmail.state(source.folder, n) for n in gmail.ACCOUNTS],
        "mail_checks": {} if source.demo else load_mail_checks(source.folder),
        "invoice_sheet": source.save_to_sheet is not None,
    }


def _updated_at() -> str | None:
    """When the sheet was last read. The demo does not change."""
    path = source.folder / "trips.csv"
    if source.demo or not path.exists():
        return None
    return datetime.fromtimestamp(path.stat().st_mtime, gps.COLOMBIA).replace(tzinfo=None).isoformat(timespec="seconds")


@app.get("/api/day")
def last_day() -> dict:
    """Yesterday or, without trips, the last day that has them."""
    trips, today = _all_trips(), _today()
    day = day_to_show(trips, today)
    return {
        "updated_at": _updated_at(),
        "yesterday": day == today - timedelta(days=1),
        "report": day and _day_reports(day, day)[0],
    }


def _day_reports(start: date, end: date, plate: str | None = None, mismatched: bool = False) -> list[dict]:
    tolls = read_tolls(invoices)[0]
    return day_reports(_all_trips(), tolls, mileage, records.fills, invoices, start, end, plate, mismatched)


@app.get("/api/days")
def list_days(start: date, end: date, plate: str | None = None, mismatched: bool = False) -> dict:
    """The records of each day, newest first, and the vehicles to choose from."""
    return {"plates": sorted(_plates()), "days": _day_reports(start, end, plate, mismatched)}


@app.get("/api/periods")
def list_periods(by: Grouping = "fortnight") -> list[dict]:
    """Totals per fortnight or month, oldest first. Feeds the selector and the trend."""
    return [
        {"start": start, "end": _period(by)(start)[1], **totals(items, source.lunch_per_day)}
        for start, items in _grouped(by).items()
    ]


@app.post("/api/update")
def update() -> dict:
    """Read the sheet again. If anything is wrong, all the previous data stays."""
    global periods, records
    try:
        trips = read_sheet(source.read_rows())
        tabs = source.read_tabs()
        new_records = read_records(tabs)
        updated = _periods_from(trips, source, new_records.rates)
    except SourceError as error:
        raise HTTPException(status_code=502, detail=[str(error)]) from error
    except SheetError as error:
        raise HTTPException(status_code=422, detail=error.problems) from error
    except ValueError as error:
        raise HTTPException(status_code=422, detail=[str(error)]) from error
    known = {item.trip.trip_id for item in _all_trips()}
    if not source.demo:
        save_trips(source.folder / "trips.csv", trips)
        save_tabs(source.folder, tabs)
    periods, records = updated, new_records
    return {
        "trips": len(trips),
        "added": sum(trip.trip_id not in known for trip in trips),
        "pending": sum(trip.pending for trip in trips),
    }


@app.get("/api/periods/{start}/summary")
def period_summary(start: date, by: Grouping = "fortnight") -> dict:
    items = _trips_in(start, by)
    now = totals(items, source.lunch_per_day)
    groups = _grouped(by)
    earlier = [day for day in groups if day < start]
    before = totals(groups[max(earlier)], source.lunch_per_day) if earlier else None
    spent = expense_total(_expenses_in(start, by))
    paid = paid_between(_all_trips(), start, _period(by)(start)[1])
    return {
        "totals": now,
        "margin": margin_percent(now),
        "changes": changes(now, before),
        "expenses": spent,
        "after_expenses": now["net"] - spent,
        "costs": cost_breakdown(items, source.lunch_per_day),
        "vehicles": rank_by(items, lambda i: i.trip.plate, lambda i: i.net),
        "clients": rank_by(items, lambda i: i.trip.client, lambda i: i.net),
        "drivers": rank_by(paid, lambda i: i.trip.driver_name, lambda i: i.driver_pay),
    }


@app.get("/api/periods/{start}/trips")
def period_trips(
    start: date, by: Grouping = "fortnight",
    driver: str | None = None, plate: str | None = None, client: str | None = None,
) -> dict:
    """Trips that meet the filters, with their totals before lunches."""
    everything = _trips_in(start, by)
    items = matching(everything, driver, plate, client)
    return {
        "all": len(everything),
        "special": sum(item.special for item in items),
        "totals": totals(items, lunch_per_day=0),
        "options": {
            "driver": sorted({item.trip.driver_name for item in everything}),
            "plate": sorted({item.trip.plate for item in everything}),
            "client": sorted({item.trip.client for item in everything}),
        },
        "trips": [
            {
                "id": item.trip.trip_id,
                "date": item.trip.trip_date,
                "pay_date": item.trip.pay_date,
                "plate": item.trip.plate,
                "driver": item.trip.driver_name,
                "client": item.trip.client,
                "route": f"{item.trip.origin} → {item.trip.destination}",
                "gross": item.trip.gross,
                "costs": item.costs,
                "net": item.net,
                "pending": item.trip.pending,
                "special": item.special,
                "driver_pay": item.driver_pay,
                "rate": item.rate,
            }
            for item in items
        ],
    }


@app.get("/api/periods/{start}/vehicles")
def period_vehicles(start: date, by: Grouping = "fortnight") -> dict:
    items, spent = _trips_in(start, by), _expenses_in(start, by)
    fills = fills_with_invoices(records.fills, invoices)
    return {
        "vehicles": vehicle_results(items, spent, fills, mileage, start, _period(by)(start)[1]),
        "billed": billed_by_vehicle(invoices, start, _period(by)(start)[1]),
        "expenses": [asdict(expense) for expense in spent],
        "kinds": totals_by_kind(spent),
        "documents": _documents(records.vehicle_documents),
        "doubtful_fills": [asdict(fill) for fill in records.fills if fill.doubtful],
        "mileage_until": max((item.day for item in mileage), default=None),
    }


@app.get("/api/periods/{start}/tolls")
def period_tolls(start: date, by: Grouping = "fortnight") -> dict:
    """Tolls written on the trips next to those billed. Only a comparison."""
    tolls, unread = read_tolls(invoices)
    return {
        **compare_tolls(_trips_in(start, by), tolls, start, _period(by)(start)[1]),
        "unread": [f"{i.number} ({i.issued_on})" for i in unread],
    }


@app.get("/api/periods/{start}/drivers")
def period_drivers(start: date, by: Grouping = "fortnight") -> dict:
    _trips_in(start, by)
    end = _period(by)(start)[1]
    paid = paid_between(_all_trips(), start, end)
    return {
        "drivers": rank_by(paid, lambda i: i.trip.driver_name, lambda i: i.driver_pay),
        "late": sum(not start <= item.trip.trip_date <= end for item in paid),
        "documents": _documents(records.driver_documents),
    }


@app.get("/api/periods/{start}/personal")
def period_personal(start: date, by: Grouping = "fortnight") -> list[dict]:
    """Family and personal money. Never added to the company's figures."""
    end = _period(by)(start)[1]
    return [asdict(movement) for movement in records.movements if start <= movement.day <= end]


@app.get("/api/credits")
def list_credits() -> list[dict]:
    today = _today()
    return [
        {
            **asdict(status.credit), "total": status.total, "interest": status.interest,
            "paid": status.paid, "balance": status.balance, "covered": status.covered,
            "next_due": status.next_due, "overdue": status.overdue(today),
        }
        for status in credit_statuses(records.credits, records.payments)
    ]


@app.get("/api/invoices")
def list_invoices() -> list[dict]:
    return [asdict(i) for i in sorted(invoices, key=lambda i: i.issued_on, reverse=True)]


def _plates() -> set[str]:
    return {item.trip.plate for item in _all_trips()} | set(source.other_plates)


def _keep(new: list[Invoice]) -> int:
    """Add the invoices, replacing those already known. Returns how many are new."""
    global invoices
    known = {invoice.key: invoice for invoice in invoices}
    updated = list((known | {invoice.key: invoice for invoice in new}).values())
    added = len(updated) - len(invoices)
    if updated != invoices:
        if not source.demo:
            save_invoices(source.folder, updated)
        invoices = updated
    return added


@app.post("/api/invoices")
async def add_invoice(request: Request) -> dict:
    """Read one invoice file. The same invoice is replaced, never added twice."""
    # Another website cannot send this type without permission, which is never given.
    if request.headers.get("content-type") != "application/octet-stream":
        raise HTTPException(status_code=415, detail=["Tipo de archivo no aceptado"])
    content = b""
    async for part in request.stream():
        content += part
        if len(content) > MAX_UPLOAD:
            raise HTTPException(status_code=413, detail=["el archivo es demasiado grande"])
    try:
        invoice = read_invoice(content, _plates())
    except InvoiceError as error:
        raise HTTPException(status_code=422, detail=[str(error)]) from error
    return {"added": _keep([invoice]) == 1, "number": invoice.number}


Account = Annotated[int, Query(ge=1, le=len(gmail.ACCOUNTS))]


@app.post("/api/gmail/connect")
def connect_gmail(account: Account = 1) -> dict:
    """Open Google's page in the browser and wait for the user's permission."""
    if source.demo:
        raise HTTPException(status_code=409, detail=["Gmail solo se conecta con tus datos reales"])
    try:
        gmail.connect(source.folder, account)
    except gmail.GmailError as error:
        raise HTTPException(status_code=502, detail=[str(error)]) from error
    return {"connected": True}


@app.post("/api/gmail/invoices")
def scan_gmail(when: Literal["today", "yesterday", "day"], account: Account = 1, day: date | None = None) -> dict:
    """Read the invoices that one account received on one day. Runs only from its button.

    The page asks for a month day by day: each one is saved, and the progress is seen.
    """
    if source.demo:
        raise HTTPException(status_code=409, detail=["Gmail solo se consulta con tus datos reales"])
    if when != "day":
        day = _today() - timedelta(days=when == "yesterday")
    if day is None:
        raise HTTPException(status_code=422, detail=["Elige una fecha"])
    plates, found, skipped = _plates(), [], []
    try:
        with gmail.open_session(source.folder, account) as session:
            for file in gmail.find_files(session, day, day):
                try:
                    found.append(read_invoice(file.content, plates))
                except InvoiceError as error:
                    skipped.append(f"{file.name}: {error}")
    except gmail.GmailError as error:
        # What was read is good: keep it, and searching again completes the rest.
        kept = f"Facturas nuevas antes del problema: {_keep(found)}."
        raise HTTPException(status_code=502, detail=[str(error), kept]) from error
    added = _keep(found)
    save_mail_check(source.folder, account, _now(), day)  # only a search that finished counts
    return {"day": day, "found": len(found), "added": added, "skipped": skipped}


@app.post("/api/invoices/sheet")
def save_invoices_to_sheet() -> dict:
    """Add to Google Sheets the invoices it does not have. Runs only from its button."""
    if source.save_to_sheet is None:
        raise HTTPException(status_code=409, detail=["Falta «invoices_spreadsheet_id» en settings.json"])
    try:
        return source.save_to_sheet(invoices)
    except SourceError as error:
        raise HTTPException(status_code=502, detail=[str(error)]) from error


@app.post("/api/mileage")
def update_mileage() -> dict:
    """Ask the GPS for the days that are missing. Runs only from its button."""
    global mileage
    trips = _all_trips()
    if source.demo or not trips:
        raise HTTPException(status_code=409, detail=["El GPS solo se consulta con tus datos reales"])
    try:
        found, problems = gps.fetch_missing(
            source.folder / "gps.json", mileage,
            {item.trip.plate for item in trips}, min(item.trip.trip_date for item in trips), _today())
    except gps.GpsError as error:
        raise HTTPException(status_code=502, detail=[str(error)]) from error
    if found:
        updated = [*mileage, *found]
        gps.save_mileage(source.folder / "mileage.csv", updated)
        mileage = updated
    return {"added": len(found), "problems": problems}


class PageFiles(StaticFiles):
    """Make the browser check for changes, so it never mixes old and new files."""

    def file_response(self, *args, **kwargs):
        response = super().file_response(*args, **kwargs)
        response.headers["Cache-Control"] = "no-cache"
        return response


# Mounted last so it does not shadow the /api routes.
app.mount("/", PageFiles(directory=ROOT / "web" / "static", html=True), name="static")
