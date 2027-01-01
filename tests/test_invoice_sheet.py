import json
from datetime import date

import pytest
import requests

from settlement.invoices import Invoice
from web.invoice_sheet import INVOICES, TOLLS, save
from web.source import SourceError, load_source


COLUMNS = INVOICES[1]


def invoice(key, day=28, **changes):
    values = {"number": "F1", "supplier": "Demo", "total": 110_500, "concept": "Diésel", "plate": "DEMO-01",
              "gallons": 10_500}
    return Invoice(key=key, issued_on=date(2026, 12, day), **(values | changes))


class FakeSheet:
    def __init__(self, rows, status=200, tolls=(TOLLS[1],)):
        self.rows, self.status, self.tolls, self.sent = rows, status, list(tolls), []

    def _answer(self, body):
        response = requests.Response()
        response.status_code = self.status
        response._content = json.dumps(body).encode()
        return response

    def get(self, url, timeout):
        rows = self.tolls if "Peajes" in url else self.rows
        return self._answer({"values": rows} if rows else {})

    def post(self, url, json, timeout):
        self.sent.append((url, json["values"]))
        return self._answer({})


def test_only_missing_invoices_are_added_at_the_end():
    sheet = FakeSheet([COLUMNS, ["", "", "", "", "", "", "", "k1"]])
    new = [invoice("k1"), invoice("k3", 30), invoice("k2", 29, gallons=0)]
    assert save(sheet, "abc", new) == {"invoices": 2, "tolls": 0}
    [(url, rows)] = sheet.sent
    assert ":append?valueInputOption=RAW&insertDataOption=OVERWRITE" in url
    assert rows == [
        [46385, "F1", "Demo", "Diésel", "DEMO-01", "", 110_500, "k2"],
        [46386, "F1", "Demo", "Diésel", "DEMO-01", 10.5, 110_500, "k3"],
    ]


def test_an_empty_tab_gets_its_titles():
    sheet = FakeSheet([])
    save(sheet, "abc", [invoice("k1")])
    assert sheet.sent[0][1][0] == COLUMNS


def test_nothing_is_sent_when_nothing_is_missing():
    sheet = FakeSheet([COLUMNS, [""] * 7 + ["k1"]])
    assert save(sheet, "abc", [invoice("k1")]) == {"invoices": 0, "tolls": 0}
    assert sheet.sent == []


def test_tolls_are_also_saved_in_their_own_tab():
    concept = "SERVICIO PEAJE NORTE de el dia 27 de diciembre placa: DEMO-01 CATEGORIA B2"
    sheet = FakeSheet([COLUMNS, [""] * 7 + ["k1"]])
    assert save(sheet, "abc", [invoice("k1", concept=concept, total=16_100)]) == {"invoices": 0, "tolls": 1}
    [(url, rows)] = sheet.sent
    assert "Peajes" in url
    assert rows == [[46383, "DEMO-01", "NORTE", "B2", 16_100, "F1", "k1"]]


def test_a_tab_with_other_data_is_never_written():
    sheet = FakeSheet([["Otra", "cosa"]])
    with pytest.raises(SourceError, match="títulos"):
        save(sheet, "abc", [invoice("k1")])
    assert sheet.sent == []


def test_missing_permission_asks_for_editor():
    with pytest.raises(SourceError, match="Editor"):
        save(FakeSheet([], 403), "abc", [invoice("k1")])


@pytest.mark.parametrize("extra, ready", [({}, False), ({"invoices_spreadsheet_id": "xyz"}, True)])
def test_writing_is_off_unless_it_is_set_up(tmp_path, extra, ready):
    settings = {"spreadsheet_id": "abc", "sheet_name": "R", "lunch_per_day": 1} | extra
    (tmp_path / "settings.json").write_text(json.dumps(settings))
    assert (load_source("private", tmp_path).save_to_sheet is not None) == ready
