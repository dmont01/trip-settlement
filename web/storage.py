"""Save and load what the app keeps in data/private/. The demo is never written."""

import json
from dataclasses import asdict
from datetime import date, datetime
from pathlib import Path

from settlement.invoices import Invoice


def _write(path: Path, data) -> None:
    """Write the file again. A failure keeps the old one."""
    temporary = path.with_name(path.name + ".tmp")
    temporary.write_text(json.dumps(data, ensure_ascii=False, indent=1, default=str), encoding="utf-8")
    temporary.replace(path)


def save_tabs(folder: Path, tabs: dict[str, list[list[str]]]) -> None:
    _write(folder / "tabs.json", tabs)


def save_invoices(folder: Path, invoices: list[Invoice]) -> None:
    _write(folder / "invoices.json", [asdict(invoice) for invoice in invoices])


def load_mail_checks(folder: Path) -> dict[str, dict[str, str]]:
    """For each Gmail account, when it was last searched and the day of mail it read."""
    path = folder / "mail_checks.json"
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}


def save_mail_check(folder: Path, account: int, at: datetime, day: date) -> None:
    check = {"at": at.isoformat(timespec="seconds"), "day": day.isoformat()}
    _write(folder / "mail_checks.json", load_mail_checks(folder) | {str(account): check})


def load_invoices(folder: Path) -> list[Invoice]:
    path = folder / "invoices.json"
    if not path.exists():
        return []
    rows = json.loads(path.read_text(encoding="utf-8"))
    return [Invoice(**row | {"issued_on": date.fromisoformat(row["issued_on"])}) for row in rows]
