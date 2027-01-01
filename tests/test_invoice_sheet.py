import json
from datetime import date

import pytest
import requests

from settlement.invoices import Invoice
from web.invoice_sheet import COLUMNS, add_missing
from web.source import SourceError, load_source


def invoice(key, day=28, **changes):
    values = {"number": "F1", "supplier": "Demo", "total": 110_500, "concept": "Diésel", "plate": "DEMO-01",
              "gallons": 10_500}
    return Invoice(key=key, issued_on=date(2026, 12, day), **(values | changes))


class FakeSheet:
    def __init__(self, rows, status=200):
        self.rows, self.status, self.sent = rows, status, []

    def _answer(self, body):
        response = requests.Response()
        response.status_code = self.status
        response._content = json.dumps(body).encode()
        return response

    def get(self, url, timeout):
        return self._answer({"values": self.rows} if self.rows else {})

    def post(self, url, json, timeout):
        self.sent.append((url, json["values"]))
        return self._answer({})


def test_only_missing_invoices_are_added_at_the_end():
    sheet = FakeSheet([COLUMNS, ["", "", "", "", "", "", "", "k1"]])
    assert add_missing(sheet, "abc", [invoice("k1"), invoice("k3", 30), invoice("k2", 29, gallons=0)]) == 2
    [(url, rows)] = sheet.sent
    assert ":append?valueInputOption=RAW" in url
    assert rows == [
        [46385, "F1", "Demo", "Diésel", "DEMO-01", "", 110_500, "k2"],
        [46386, "F1", "Demo", "Diésel", "DEMO-01", 10.5, 110_500, "k3"],
    ]


def test_an_empty_tab_gets_its_titles():
    sheet = FakeSheet([])
    add_missing(sheet, "abc", [invoice("k1")])
    assert sheet.sent[0][1][0] == COLUMNS


def test_nothing_is_sent_when_nothing_is_missing():
    sheet = FakeSheet([COLUMNS, [""] * 7 + ["k1"]])
    assert add_missing(sheet, "abc", [invoice("k1")]) == 0
    assert sheet.sent == []


def test_a_tab_with_other_data_is_never_written():
    sheet = FakeSheet([["Otra", "cosa"]])
    with pytest.raises(SourceError, match="títulos"):
        add_missing(sheet, "abc", [invoice("k1")])
    assert sheet.sent == []


def test_missing_permission_asks_for_editor():
    with pytest.raises(SourceError, match="Editor"):
        add_missing(FakeSheet([], 403), "abc", [invoice("k1")])


@pytest.mark.parametrize("extra, ready", [({}, False), ({"invoices_spreadsheet_id": "xyz"}, True)])
def test_writing_is_off_unless_it_is_set_up(tmp_path, extra, ready):
    settings = {"spreadsheet_id": "abc", "sheet_name": "R", "lunch_per_day": 1} | extra
    (tmp_path / "settings.json").write_text(json.dumps(settings))
    assert (load_source("private", tmp_path).save_to_sheet is not None) == ready
