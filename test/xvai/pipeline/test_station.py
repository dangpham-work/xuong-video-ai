import pytest

from app.xvai.pipeline.station import (
    StationError,
    StationResult,
    get_station,
    load_builtin_stations,
    registered_stations,
    station,
)


def test_register_and_get():
    @station("demo_t12")
    def run(ctx, params):
        return StationResult(notes=["ok"])

    assert get_station("demo_t12") is run
    assert "demo_t12" in registered_stations()


def test_duplicate_name_rejected():
    @station("demo_dup")
    def a(ctx, params):
        return StationResult()

    with pytest.raises(ValueError):
        station("demo_dup")(a)


def test_bad_name_rejected():
    with pytest.raises(ValueError):
        station("Bad-Name")


def test_unknown_station_lists_known():
    @station("demo_known")
    def run(ctx, params):
        return StationResult()

    with pytest.raises(KeyError, match="demo_known"):
        get_station("khong_co")


def test_station_error_keeps_vietnamese_message():
    err = StationError("Không có clip nào dùng được")
    assert err.message_vi == "Không có clip nào dùng được"
    assert str(err) == "Không có clip nào dùng được"


def test_result_defaults():
    r = StationResult()
    assert r.fallback is None and r.notes == []


def test_load_builtin_stations_imports_package():
    load_builtin_stations()  # gói app.xvai.stations import được, không lỗi
