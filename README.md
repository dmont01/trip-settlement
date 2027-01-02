# Trip Settlement

A web dashboard that shows a board of directors how a freight business is doing:
income, costs and net profit for each fortnight or month.

Trip records usually live in spreadsheets, where it is hard to see which trips,
vehicles or clients really make money. This project checks those records, does the
calculations and presents the results on one clear page.

> All the data in this repository is fictional.

## What it shows

- **Summary:** income, costs, profit, margin and changes from the previous period.
- **Trips, drivers and clients:** details and rankings, with filters.
- **Vehicles:** results, expenses and fuel consumption.
- **Tolls:** what was noted on each trip compared with what was invoiced.
- **Invoices and credits:** electronic invoices and approximate balances.

It can also read Google Sheets, Gmail invoices and GPS mileage. These connections are
optional, run only when a button is pressed, and are turned off in the demo.

## Android app

The summary is also an Android app (Android 9 or later). It starts with the last day: trips,
kilometers, and the tolls and fuel written down next to those invoiced. Earlier days can be
filtered by dates, by vehicle, or by tolls that do not match. It is read-only: the server does
every calculation. The last summary is kept encrypted to see it without a connection, and real data can
only be read from another device with an access key.

<p>
  <img src="docs/images/android-day.png" width="230" alt="The last day: trips, kilometers, and tolls and fuel, written and invoiced, per vehicle">
  <img src="docs/images/android-records.png" width="230" alt="Earlier days, filtered by dates, by vehicle and by tolls that do not match">
  <img src="docs/images/android-month.png" width="230" alt="Summary of a month in dark mode: net profit, income, costs and trips, each with its change">
</p>

## Built with

- **Dashboard:** Python, FastAPI, pytest, and plain HTML, CSS and JavaScript. No database or
  build step.
- **Android app:** Kotlin and Jetpack Compose.

## Try the demo

In PowerShell:

```powershell
git clone https://github.com/dmont01/trip-settlement.git
cd trip-settlement
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
.venv\Scripts\python -m uvicorn web.app:app
```

Then open http://127.0.0.1:8000. To run the tests:

```powershell
.venv\Scripts\python -m pytest
```

## How it is organized

- `settlement/`: validation and calculations, separate from the web.
- `web/`: the API, the page and the optional connections.
- `android/`: the Android app.
- `data/demo/`: fictional data.
- `tests/`: automated tests.

## About this project

This is my first portfolio project. I define the product and its business rules, and
I use Claude Code to implement them in small, tested changes.
