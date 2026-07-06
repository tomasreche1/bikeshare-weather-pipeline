"""Unit tests for the transform step — run with: pytest"""

import pandas as pd

from src.transform import transform_trips


def test_derived_columns():
    df = pd.DataFrame([{
        "started_at": pd.Timestamp("2026-06-06 17:30:00"),  # a Saturday
        "ended_at": pd.Timestamp("2026-06-06 17:45:00"),
        "trip_minutes": 15.0,
        "member_casual": "  Member ",
        "start_station_name": " Grove St PATH ",
        "end_station_name": "Hamilton Park",
    }])
    out = transform_trips(df)
    row = out.iloc[0]
    assert str(row["trip_date"]) == "2026-06-06"
    assert row["start_hour"] == 17
    assert row["weekday"] == "Saturday"
    assert bool(row["is_weekend"]) is True
    assert row["member_casual"] == "member"
    assert row["start_station_name"] == "Grove St PATH"


def test_weekday_flag():
    df = pd.DataFrame([{
        "started_at": pd.Timestamp("2026-06-03 08:00:00"),  # a Wednesday
        "ended_at": pd.Timestamp("2026-06-03 08:10:00"),
        "trip_minutes": 10.0,
        "member_casual": "casual",
        "start_station_name": "A",
        "end_station_name": "B",
    }])
    out = transform_trips(df)
    assert bool(out.iloc[0]["is_weekend"]) is False
    assert out.iloc[0]["weekday"] == "Wednesday"
