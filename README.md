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

## Built with

Python, FastAPI, pytest, and plain HTML, CSS and JavaScript. No database or build step.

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
- `data/demo/`: fictional data.
- `tests/`: automated tests.

## About this project

This is my first portfolio project. I define the product and its business rules, and
I use Claude Code to implement them in small, tested changes.
