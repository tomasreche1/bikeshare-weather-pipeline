"""Unit tests for the data-quality rules — run with: pytest"""

import pandas as pd
import pytest

from src.validate import validate_trips

RULES = {
    "min_trip_minutes": 1,
    "max_trip_minutes": 1440,
    "lat_bounds": [40.60, 40.90],
    "lng_bounds": [-74.20, -73.90],
}


def make_trip(ride_id="r1", started="2026-06-01 08:00:00",
              ended="2026-06-01 08:15:00", lat=40.72, lng=-74.04):
    return {
        "ride_id": ride_id, "rideable_type": "classic_bike",
        "started_at": started, "ended_at": ended,
        "start_station_name": "A", "start_station_id": "S1",
        "end_station_name": "B", "end_station_id": "S2",
        "start_lat": lat, "start_lng": lng,
        "end_lat": lat, "end_lng": lng,
        "member_casual": "member",
    }


def test_valid_trip_passes():
    df = pd.DataFrame([make_trip()])
    clean, report = validate_trips(df, RULES)
    assert len(clean) == 1
    assert report["rows_out"] == 1
    assert report["reject_rate_pct"] == 0.0


def test_duplicate_ride_ids_are_removed():
    df = pd.DataFrame([make_trip("dup"), make_trip("dup")])
    clean, report = validate_trips(df, RULES)
    assert len(clean) == 1
    assert report["rejected_duplicate_ride_id"] == 1


def test_implausible_durations_are_rejected():
    too_short = make_trip("short", ended="2026-06-01 08:00:20")   # 20 seconds
    too_long = make_trip("long", ended="2026-06-03 08:00:00")     # 2 days
    df = pd.DataFrame([make_trip("ok"), too_short, too_long])
    clean, report = validate_trips(df, RULES)
    assert list(clean["ride_id"]) == ["ok"]
    assert report["rejected_implausible_duration"] == 2


def test_out_of_area_coordinates_are_rejected():
    in_paris = make_trip("paris", lat=48.85, lng=2.35)
    df = pd.DataFrame([make_trip("ok"), in_paris])
    clean, report = validate_trips(df, RULES)
    assert list(clean["ride_id"]) == ["ok"]
    assert report["rejected_out_of_area_coords"] == 1


def test_bad_timestamps_are_rejected():
    broken = make_trip("broken", started="not-a-date")
    df = pd.DataFrame([make_trip("ok"), broken])
    clean, report = validate_trips(df, RULES)
    assert list(clean["ride_id"]) == ["ok"]
    assert report["rejected_bad_timestamp"] == 1


def test_missing_required_column_raises():
    df = pd.DataFrame([make_trip()]).drop(columns=["ride_id"])
    with pytest.raises(ValueError, match="missing expected columns"):
        validate_trips(df, RULES)
