"""Transform step: derive the analysis-ready columns downstream teams need."""

import logging

import pandas as pd

logger = logging.getLogger(__name__)


def transform_trips(trips: pd.DataFrame) -> pd.DataFrame:
    """Add derived columns used by the warehouse marts.

    - trip_date / start_hour / weekday for time-based analysis
    - trip_minutes is already computed during validation
    - normalized member flag
    """
    df = trips.copy()

    df["trip_date"] = df["started_at"].dt.date
    df["start_hour"] = df["started_at"].dt.hour
    df["weekday"] = df["started_at"].dt.day_name()
    df["is_weekend"] = df["started_at"].dt.dayofweek >= 5
    df["member_casual"] = df["member_casual"].str.strip().str.lower()
    df["trip_minutes"] = df["trip_minutes"].round(2)

    # Station names occasionally carry stray whitespace in the source files
    for col in ["start_station_name", "end_station_name"]:
        df[col] = df[col].str.strip()

    logger.info("Transformed %d trips (added date/hour/weekday columns)", len(df))
    return df
