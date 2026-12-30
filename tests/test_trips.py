import pytest

from settlement.trips import load_trips

HEADER = "trip_id,trip_date,plate,driver_id,driver_name,client,origin,destination,gross,fuel,tolls,loading\n"
GOOD = "T-1,2026-02-10,DEMO-01,DRV-001,Demo,Client,A,B,500000,100000,0,0\n"


def write(tmp_path, *rows):
    path = tmp_path / "trips.csv"
    path.write_text(HEADER + "".join(rows), encoding="utf-8")
    return path


def test_loads_a_valid_trip(tmp_path):
    [trip] = load_trips(write(tmp_path, GOOD))
    assert trip.gross == 500_000


@pytest.mark.parametrize(
    "bad_row",
    [
        GOOD.replace("T-1", "T-2").replace("500000", "-1"),
        GOOD.replace("T-1", "T-2").replace("500000", ""),
        GOOD.replace("T-1", "T-2").replace("2026-02-10", "2026-02-30"),
        GOOD,  # duplicate id
    ],
)
def test_reports_the_line_of_an_invalid_trip(tmp_path, bad_row):
    with pytest.raises(ValueError, match="line 3"):
        load_trips(write(tmp_path, GOOD, bad_row))
