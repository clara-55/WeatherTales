from datetime import datetime, timezone

from app.etl.holidays import clean_holiday

RAW = {
    "date": "2026-12-26",
    "localName": "Sant Esteve",
    "name": "St. Stephen's Day",
    "countryCode": "ES",
    "global": False,
    "counties": ["ES-CT"],
}


def test_clean_holiday_turns_the_date_into_a_utc_datetime():
    assert clean_holiday(RAW)["date"] == datetime(2026, 12, 26, tzinfo=timezone.utc)


def test_clean_holiday_keeps_the_regions():
    assert clean_holiday(RAW)["regions"] == ["ES-CT"]


def test_national_holiday_has_no_regions():
    assert clean_holiday({**RAW, "global": True, "counties": None})["regions"] == []