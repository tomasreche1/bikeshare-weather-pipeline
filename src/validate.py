"""Data-quality validation: every check is counted so the pipeline can
report exactly what was rejected and why (nothing is silently dropped).
"""

import logging

import pandas as pd

logger = logging.getLogger(__name__)

REQUIRED_COLUMNS = [
    "ride_id", "rideable_type", "started_at", "ended_at",
    "start_station_name", "start_station_id",
    "end_station_name", "end_station_id",
    "start_lat", "start_lng", "end_lat", "end_lng",
    "member_casual",
]


def validate_trips(trips: pd.DataFrame, rules: dict) -> tuple[pd.DataFrame, dict]:
    """Apply data-quality rules; return (clean_df, quality_report).

    Checks, in order:
      1. Required columns present (hard failure if not)
      2. Duplicate ride_id removed
      3. Unparseable timestamps removed
      4. Trips with implausible duration removed (config bounds)
      5. Trips with coordinates outside the service area removed
    """
    report: dict = {"rows_in": len(trips)}

    missing = [c for c in REQUIRED_COLUMNS if c not in trips.columns]
    if missing:
        raise ValueError(
            f"Source schema changed — missing expected columns: {missing}"
        )

    df = trips.copy()

    # -- 2. duplicates --------------------------------------------------
    before = len(df)
    df = df.drop_duplicates(subset="ride_id", keep="first")
    report["rejected_duplicate_ride_id"] = before - len(df)

    # -- 3. timestamps ---------------------------------------------------
    df["started_at"] = pd.to_datetime(df["started_at"], format="mixed",
                                      errors="coerce")
    df["ended_at"] = pd.to_datetime(df["ended_at"], format="mixed",
                                    errors="coerce")
    before = len(df)
    df = df.dropna(subset=["started_at", "ended_at"])
    report["rejected_bad_timestamp"] = before - len(df)

    # -- 4. duration -----------------------------------------------------
    df["trip_minutes"] = (
        (df["ended_at"] - df["started_at"]).dt.total_seconds() / 60.0
    )
    before = len(df)
    df = df[
        (df["trip_minutes"] >= rules["min_trip_minutes"])
        & (df["trip_minutes"] <= rules["max_trip_minutes"])
    ]
    report["rejected_implausible_duration"] = before - len(df)

    # -- 5. coordinates ----------------------------------------------------
    for col in ["start_lat", "start_lng", "end_lat", "end_lng"]:
        df[col] = pd.to_numeric(df[col], errors="coerce")
    lat_lo, lat_hi = rules["lat_bounds"]
    lng_lo, lng_hi = rules["lng_bounds"]
    before = len(df)
    df = df[
        df["start_lat"].between(lat_lo, lat_hi)
        & df["end_lat"].between(lat_lo, lat_hi)
        & df["start_lng"].between(lng_lo, lng_hi)
        & df["end_lng"].between(lng_lo, lng_hi)
    ]
    report["rejected_out_of_area_coords"] = before - len(df)

    report["rows_out"] = len(df)
    report["reject_rate_pct"] = round(
        100 * (report["rows_in"] - report["rows_out"]) / max(report["rows_in"], 1), 2
    )

    logger.info(
        "Validation: %d rows in -> %d rows out (%.2f%% rejected)",
        report["rows_in"], report["rows_out"], report["reject_rate_pct"],
    )
    return df.reset_index(drop=True), report


def validate_weather(weather: pd.DataFrame) -> dict:
    """Sanity checks on the weather feed (API data can have gaps)."""
    report = {
        "weather_days": len(weather),
        "weather_days_missing_temp": int(weather["temp_max_c"].isna().sum()),
        "weather_days_missing_precip": int(
            weather["precipitation_mm"].isna().sum()
        ),
    }
    logger.info("Weather validation: %s", report)
    return report
